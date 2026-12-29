"""Local source dependencies. No remote resolution, hooks or implicit updates."""
from pathlib import Path
import hashlib,json,re,os,tempfile
VERSION='1.0.0-rc.1'

def digest(b):return hashlib.sha256(b).hexdigest()
def save(p,data):
    if p.is_symlink():raise ValueError('Refusing a linked project file.')
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:f.write(data)
    os.replace(f.name,p)

def write(p,doc):save(p,(json.dumps(doc,indent=2,sort_keys=True)+'\n').encode())
def module(name):
    if not isinstance(name,str) or not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',name):raise ValueError('Use a simple module name.')
    return name+'.ur'
def read(p):
    if p.is_symlink():raise ValueError('Linked project metadata is unsupported.')
    value=json.loads(p.read_bytes())
    if not isinstance(value,dict):raise ValueError('Expected a JSON object in '+p.name)
    return value

def init(root):
    root.mkdir(parents=True,exist_ok=True)
    if any((root/x).exists() or (root/x).is_symlink() for x in ('uran.json','uran.lock')):
        raise ValueError('Project metadata already exists.')
    if not (root/'main.ur').exists():
        with (root/'main.ur').open('x',encoding='utf8') as f:f.write('fn main() {\n    print("Hello, Uranium!")\n}\n')
        if not (root/'main.out').exists():
            with (root/'main.out').open('x',encoding='utf8') as f:f.write('Hello, Uranium!\n')
    write(root/'uran.json',dict(name=root.name,version='0.1.0',language=VERSION,entry='main.ur',dependencies={}))
    write(root/'uran.lock',{})

def inspect(root):
    m=read(root/'uran.json')
    deps=m.get('dependencies',{})
    if not isinstance(deps,dict):raise ValueError('Invalid dependencies.')
    lock=read(root/'uran.lock') if deps or (root/'uran.lock').exists() else {}
    if set(deps)!=set(lock):raise ValueError('Lockfile and dependencies disagree. Restore both from the same revision.')
    for name,sha in lock.items():
        f=root/module(name)
        if f.is_symlink() or not f.is_file() or digest(f.read_bytes())!=sha:
            raise ValueError('Integrity check failed for '+name+'. Restore the locked file before building.')
    return m,lock

def modify(action,source):
    root=Path.cwd()
    m,lock=inspect(root)
    if action=='deps':
        print(json.dumps(lock,indent=2));return
    if source is None:raise ValueError('Provide a local .ur file or a dependency name.')
    name=source.stem if action=='add' else str(source)
    target=root/module(name)
    deps=m.setdefault('dependencies',{})
    if action=='add':
        if source.suffix!='.ur' or source.is_symlink() or not source.is_file():raise ValueError('Use a local .ur source file.')
        if target.exists() or target.is_symlink() or name in deps:raise ValueError('Name in use. Choose another module name.')
        deps[name]=os.path.relpath(source.resolve(),root)
    elif name not in deps:raise ValueError('Unknown dependency.')
    if action=='remove':
        # Untrack the verified copy. Never remove user-edited source.
        lock.pop(name);deps.pop(name)
        print('Untracked. The sibling source remains a local module.')
    else:
        origin=root/deps[name]
        if origin.suffix!='.ur' or origin.is_symlink() or not origin.is_file():raise ValueError('Invalid local dependency source.')
        data=origin.read_bytes()
        from .parser import Parser
        declarations=Parser(data.decode('utf-8-sig'),origin.name).program()
        if any(d.t.text=='main' for d in declarations):raise ValueError('Import a library without main.')
        lock[name]=digest(data)
        if action=='add':
            with target.open('xb') as f:f.write(data)
        else:save(target,data)
    write(root/'uran.lock',lock);write(root/'uran.json',m)
