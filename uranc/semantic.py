"""Structured value SSA with an explicit ordered state chain.

Mutable bindings denote stable cells. Each store produces a new state, never
a new definition of its address. Regions take state and yield it to their
parent. This lets the proof pass ignore values derived from mutable storage.
"""
import re
from .ir import Expr, Block
from .ranges import visit

MIN,MAX=-(1<<63),(1<<63)-1
NAME=re.compile(r'(?<![A-Za-z0-9_])r_\d+')
LITERAL=re.compile(r'INT64_C\(([0-9]+)\)')
def refs(x):
    if isinstance(x,Expr):
        for j,arg in enumerate(x.args):
            if (x.op in ('field','member') and j==1) or (x.op in ('call','library') and j==0):continue
            yield from refs(arg)
    elif isinstance(x,str) and not x.startswith('RT_LITERAL'):
        yield from NAME.findall(re.sub(r'\.m_\w+\s*=', '',x))

def interval(x,env,dimensions):
    if isinstance(x,str):
        if x in env:return env[x]
        m=LITERAL.fullmatch(x)
        if m:return (int(m[1]),)*2
        if x=='0':return (0,0)
        if x=='INT64_MIN':return (MIN,MIN)
        return
    if not isinstance(x,Expr):return
    if x.op=='byte':return 0,255
    if x.op=='len':return dimensions.get(x.args[0],(0,MAX))
    if x.op=='text_len':return 0,MAX
    if x.op!='checked':return
    op,a,b,_=x.args
    u=interval(a,env,dimensions)
    v=interval(b,env,dimensions)
    if not u or not v:return
    if op=='add':p=(u[0]+v[0],u[1]+v[1])
    elif op=='sub':p=(u[0]-v[1],u[1]-v[0])
    elif op=='mul':
        products=[a*b for a in u for b in v]
        p=(min(products),max(products))
    elif op=='mod' and v[0]>0 and u[0]>=0:p=(0,min(u[1],v[1]-1))
    else:return
    if MIN<=p[0]<=p[1]<=MAX:return p

def verify(graph):
    seen=set()
    def define(x):
        if not x or x in seen:raise ValueError('Duplicate or empty SSA definition '+str(x))
        seen.add(x)
    def region(g,outer):
        available=set(outer)
        state=g['entry']
        define(state)
        for x in g['arguments']:
            define(x);available.add(x)
        for op in g['ops']:
            if op['in']!=state:raise ValueError('Broken state chain')
            missing=set(op['uses'])-available
            if missing:raise ValueError('Use before definition: '+str(sorted(missing)))
            for child in op['regions']:region(child,available)
            if op['result']:
                if not op['type'] or op['type']=='void':raise ValueError('Untyped SSA result')
                define(op['result']);available.add(op['result'])
            state=op['out'];define(state)
        if state!=g['yield']:raise ValueError('Incorrect state yield')
    for fn in graph:region(fn['region'],set())

def analyze(unit,enabled,event):
    state_id=0
    graph=[]
    edits=[]
    def state():
        nonlocal state_id
        state_id+=1
        return '%s'+str(state_id)
    assigned={i.args[0] for f in unit.functions for i in visit(f.body)
              if i.op=='assign' and isinstance(i.args[0],str)}
    def region(block,env,dims,args,fn,top=False):
        env,dims=env.copy(),dims.copy()
        token=state()
        g=dict(entry=token,arguments=args,ops=[],cleanup=block.cleanup)
        stack=0
        for i in block.ops:
            a=i.args
            kind=i.op
            sub=[]
            result=''
            ty=i.typ
            proof=None
            label=kind
            uses=[ref for x in a if not isinstance(x,Block) for ref in refs(x)]
            if kind in ('for','each'):
                lo,hi=(interval(x,env,dims) for x in a[:2])
                inner=env.copy()
                if lo and hi and lo[0]<hi[1]:
                    proof=inner[i.dest]=(lo[0],hi[1]-1)
                sub.append(region(a[2],inner,dims,{i.dest:'int'},fn))
            elif kind=='while':
                # Condition is a region with a boolean terminator.
                check=region(a[0],env,dims,{},fn)
                check['condition']=a[1]
                uses=[]
                sub=[check,region(a[2],env,dims,{},fn)]
            elif kind=='if':
                sub=[region(b,env,dims,{},fn) for b in a[1:] if b]
            elif kind=='size':
                n=interval(a[0],env,dims)
                if n and n[0]>=0:dims[i.dest]=n
                result=i.dest
                ty='storage:'+a[1]
            elif kind=='alloc':
                if top and fn.id=='main' and a[1]=='array' and 'stack' in enabled:
                    n=unit.literal_lengths.get(i.dest,0)
                    if 0<n and stack+n*8<=4096:
                        stack+=n*8
                        edits.append((i,'stack',n,'fixed main-local array, lexical lifetime, at most 4096 bytes total'))
            elif kind in ('value','owner','file'):
                result=i.dest
                x=a[0]
                if isinstance(x,Expr):
                    label=x.op if x.op!='library' else 'library.'+x.args[0]
                if ty=='int':
                    proof=interval(x,env,dims)
                    i.interval=proof
                    if proof and result not in assigned:env[result]=proof
                    if isinstance(x,Expr) and x.op=='checked' and proof and 'interval' in enabled:
                        op,l,r,_=x.args
                        replacement=Expr({'add':'+','sub':'-','mul':'*','mod':'%'}[op],(l,r),'int')
                        edits.append((i,'interval',replacement,f'signed result in {proof}'))
                    if isinstance(x,Expr) and x.op=='index' and 'bounds' in enabled and 'interval' in enabled:
                        idx,base,_=x.args
                        rng=interval(idx,env,dims)
                        if rng and rng!=(0,255) and base in dims and 0<=rng[0]<=rng[1]<dims[base][0]:
                            edits.append((i,'interval',idx,f'index {rng} inside length ≥ {dims[base][0]}'))
            elif kind=='invoke' and isinstance(a[0],Expr) and a[0].op=='library':
                label='library.'+a[0].args[0]
            after=state()
            g['ops'].append({'line':i.token.line,'op':label,'type':ty,'result':result,
                'in':token,'out':after,'uses':uses,'range':proof,'regions':sub,
                'operands':[str(x) for x in a if not isinstance(x,Block)]})
            token=after
        g['yield']=token
        return g
    for f in unit.functions:
        args={v.name:v.typ for _,v in f.params}
        graph.append(dict(function=f.id,effects=sorted(f.summary),pure=not f.summary,
            parameters={v.name:('exclusive' if v.writable else 'shared',v.kind) for _,v in f.params},
            region=region(f.body,{}, {},args,f,True)))
    verify(graph)
    for i,tag,x,why in edits:
        if tag=='stack':i.stack=x
        else:i.args=(x,)
        event(i,tag,why)
    return graph


def reduction(loop,unit):
    """One nonnegative contribution per iteration, no hidden writes."""
    if any(hasattr(loop,t) for t in ('guard','filtered','plan','histogram')):return
    lo,hi,body=loop.args
    if lo!='INT64_C(0)' or not body.ops:return
    tail=body.ops[-1]
    if tail.op!='assign':return
    dest,rhs=tail.args
    if not isinstance(dest,str) or not isinstance(rhs,Expr) or rhs.op!='checked':return
    op,old,inc,site=rhs.args
    if op!='add' or not isinstance(inc,str):return
    defs={}
    for ins in body.ops[:-1]:
        if ins.op!='value' or ins.dest==dest:return
        expr=ins.args[0]
        if isinstance(expr,Expr) and expr.op not in ('byte','element','text_index','index','+','-','*','%','len','text_len'):
            return
        defs[ins.dest]=ins
    if dest not in unit.symbols or old not in defs or defs[old].args!=(dest,) or inc not in defs:return
    rng=getattr(defs[inc],'interval',None)
    if not rng or rng[0]<0 or not 1<=rng[1]<=2**31:return
    # The stop bound is a frozen expression, never the mutable accumulator.
    if hi==dest:return
    tail.fast=Expr('+',(old,inc),'int')
    cap=rng[1]
    return f'({hi} >= 0 && {hi} <= INT64_MAX / INT64_C({cap}) && {dest} <= INT64_MAX - {hi} * INT64_C({cap}))'
