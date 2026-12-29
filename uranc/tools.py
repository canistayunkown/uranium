"""Project tools. No network, external plugins, or execution during packaging."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,re,sys,os
from .lexer import lex
from .diagnostics import Problem
from .checker import translate_file,compile_project
from .parser import Parser

def format_text(text):
    # Keep newlines significant. Ignore delimiters inside strings and comments.
    depth=0
    out=[]
    for line in text.splitlines():
        clean=line.strip()
        if not clean:
            if out and out[-1]:out.append('')
            continue
        tokens=[t.text for t in lex(clean,'<format>')][:-1]
        pad=depth-int(bool(tokens) and tokens[0]=='}')
        out.append('    '*max(0,pad)+clean)
        depth+=tokens.count('{')-tokens.count('}')
    return '\n'.join(out).rstrip()+'\n'

def tools(opts,code,notes):
    src=opts.source
    text=src.read_text(encoding='utf-8-sig')
    result=''
    if opts.action=='fmt':
        result=format_text(text)
        # Formatting changes indentation and blank lines only.
        before=[x.text for x in lex(text,str(src)) if x.text!='\n']
        after=[x.text for x in lex(result,str(src)) if x.text!='\n']
        if before!=after:raise ValueError('Formatter changed tokens.')
        Parser(result,str(src)).program()
    elif opts.action=='ir':
        result=json.dumps(opts.settings['report']['ssa'],indent=2,ensure_ascii=False)
    elif opts.action=='lint':
        toks=list(lex(text,str(src)))
        from collections import Counter
        seen=Counter(t.text for t in toks)
        for t,u in zip(toks,toks[1:]):
            if t.text in ('let','var') and seen[u.text]==1:
                result+=f'{src}:{u.line}:{u.col}  {u.text} is declared but never read.\n'
        result=result or 'No unused locals found.\n'
    elif opts.action=='doc':
        result='# '+src.stem+'\n\n'
        lines=text.splitlines()
        for node in Parser(text,str(src)).program():
            if node.kind=='use':continue
            i=node.t.line-1
            desc=[]
            for prev in reversed(lines[:i]):
                if not prev.strip().startswith('//'):break
                desc.insert(0,prev.strip()[2:].strip())
            signature=lines[i].split('{')[0].strip()
            result+='## '+node.t.text+'\n\n    '+signature+'\n\n'+' '.join(desc)+'\n\n'
    elif opts.action=='pack':
        if not opts.output:raise ValueError('Supply -o project.zip.')
        visited=set()
        def collect(path):
            p=path.resolve(strict=True)
            if p.parent!=src.resolve().parent:raise ValueError('Import outside project.')
            if p in visited:return
            visited.add(p)
            for decl in Parser(p.read_text(encoding='utf-8-sig'),str(p)).program():
                if decl.kind=='use':collect(p.with_name(decl.t.text+'.ur'))
        collect(src)
        with ZipFile(opts.output,'x',ZIP_DEFLATED) as out:
            for p in sorted(visited):out.write(p,p.name)
            out.writestr('uran.json',json.dumps(dict(entry=src.name,language='0.4',files=sorted(p.name for p in visited))))
        return
    if opts.output:
        with opts.output.open('x',encoding='utf8') as f:f.write(result)
    else:print(result,end='\n' if not result.endswith('\n') else '')

def serve(inp=None,out=None):
    """Minimal LSP 3.x full sync. Unsaved entry buffer, imports from disk."""
    from urllib.parse import urlparse,unquote
    inp=inp or sys.stdin.buffer
    out=out or sys.stdout.buffer
    def send(msg):
        body=json.dumps(dict(jsonrpc='2.0',**msg),ensure_ascii=False).encode()
        out.write(f'Content-Length: {len(body)}\r\n\r\n'.encode()+body);out.flush()
    while True:
        headers={}
        while True:
            raw=inp.readline()
            if not raw:return
            if not raw.strip():break
            key,val=raw.decode().split(':',1)
            headers[key.lower()]=val.strip()
        length=int(headers['content-length'])
        if not 0<length<=16777216:return
        req=json.loads(inp.read(length))
        method=req.get('method')
        if method=='exit':return
        if method=='initialize':
            send(dict(id=req['id'],result=dict(capabilities=dict(textDocumentSync=1))))
        elif method in ('textDocument/didChange','textDocument/didOpen','textDocument/didClose'):
            params=req['params'];td=params['textDocument'];uri=td['uri']
            url=urlparse(uri)
            if url.scheme!='file' or url.netloc not in ('','localhost'):continue
            path=unquote(url.path)
            if os.name=='nt' and path.startswith('/'):path=path[1:]
            errors=[]
            if method!='textDocument/didClose':
                text=td['text'] if 'text' in td else params['contentChanges'][-1]['text']
                try:compile_project(path,text)
                except (Problem,OSError,ValueError) as e:
                    t=getattr(e,'token',None)
                    row=t.line-1 if t else 0
                    col=t.col-1 if t else 0
                    start=dict(line=row,character=col)
                    errors.append(dict(range=dict(start=start,end=dict(line=row,character=col+1)),severity=1,source='uran',message=str(e)))
            send(dict(method='textDocument/publishDiagnostics',params=dict(uri=uri,diagnostics=errors)))
        elif 'id' in req:
            send(dict(id=req['id'],result=None) if method=='shutdown' else dict(id=req['id'],error=dict(code=-32601,message='Unsupported method')))
