"""Cross-language integer kernels. Python oracles do not use the Uranium AST."""
from timing import *
from catalog import cases
sys.path.insert(0,str(ROOT))
from uranc.parser import Parser
def expr(a,rs):
    op,t,p=a.kind,a.t.text,a.parts
    if op=='literal':return t
    if op=='binary':
        sym={'and':'&&','or':'||'}.get(t,t)
        return '('+expr(p[0],rs)+' '+sym+' '+expr(p[1],rs)+')'
    if op=='access':
        if not p[0]:return t
        ix=expr(p[0],rs)
        if rs:ix='('+ix+') as usize'
        e=t+'['+ix+']'
        return '('+e+' as i64)' if rs and t=='a' else e
    raise ValueError(a)
def body(block,rs):
    result=[]
    v=lambda x:expr(x,rs)
    nest=lambda b:'{\n'+body(b,rs)+'\n}'
    for a in block:
        op,t,p=a.kind,a.t.text,a.parts
        if op=='array':
            n=v(p[2])
            s=f'let mut {t}=vec![0i64;{n}];' if rs else f'std::vector<I> {t}({n});'
        elif op in ('let','var'):
            s=(('let mut '+t+':i64') if rs else 'I '+t)+'='+v(p[0])+';'
        elif op=='assign':s=v(p[0])+t+v(p[1])+';'
        elif op=='if':s='if ('+v(p[0])+') '+nest(p[1])+(' else '+nest(p[2]) if p[2] else '')
        elif op=='while':s='while ('+v(p[0])+') '+nest(p[1])
        elif op=='for':
            i=p[0].text
            lo,hi=v(p[1]),v(p[2])
            head=f'for {i} in ({lo}i64)..({hi})' if rs and lo.isdigit() else f'for {i} in ({lo})..({hi})' if rs else f'for(I {i}={lo},end_{i}={hi};{i}<end_{i};++{i})'
            s=head+nest(p[3])
        else:raise ValueError(op)
        result.append(s)
    return '\n'.join(result)

def generate(d):
    uran=cpp=rs=branches=arms=select=''
    for i,(family,name,code,_) in enumerate(cases):
        src=f'fn job{i}(a: text) -> int {{\nlet n=len(a)\nvar z=0\n{code}\nreturn z\n}}\n'
        uran+=f'// {family} | {name}\n'+src
        block=Parser(src,name).program()[0].parts[2][1:-1]
        cpp+=f'I job{i}(const std::vector<unsigned char>& a){{I n=a.size();\n'+body(block,False)+'\nreturn z;}\n'
        rs+=f'fn job{i}(a:&[u8])->i64{{let n=a.len() as i64;\n'+body(block,True)+'\nz}\n'
        branches+=f'if id=={i} {{z=job{i}(a)}}\n'
        arms+=f'{i}=>job{i}(&a),\n'
        select+=f'case {i}: z=job{i}(a);break;\n'
    uran+='fn main(){\nlet id=arg(0,0)\nlet a=read_file(arg_text(1,"input.bin"))\nvar z=0\nlet t=seconds()\n'+branches+'let stop=seconds()\nprint(stop-t)\nprint(z)\n}\n'
    cpp='''#include <vector>
#include <chrono>
#include <cstdlib>
#include <cstdio>
#include <fstream>
using I=long long;
'''+cpp+'''int main(int,char** v){
I id=atoll(v[1]);
std::ifstream f(v[2],std::ios::binary|std::ios::ate);
std::vector<unsigned char>a(f.tellg());f.seekg(0);f.read((char*)a.data(),a.size());
I z=0;auto t=std::chrono::steady_clock::now();
switch(id){
'''+select+r'''}
printf("%.12f\n%lld\n",std::chrono::duration<double>(std::chrono::steady_clock::now()-t).count(),z);}
'''
    rs='#![allow(unused)]\n'+rs+'''fn main(){
let args:Vec<_>=std::env::args().collect();
let id:i64=args[1].parse().unwrap();
let a=std::fs::read(&args[2]).unwrap();
let t=std::time::Instant::now();
let z=match id {
'''+arms+r'''_=>panic!()};
println!("{}\n{}",t.elapsed().as_secs_f64(),z);}
'''
    for ext,code in [('ur',uran),('cpp',cpp),('rs',rs)]:
        (d/('suite.'+ext)).write_text(code,encoding='utf8')
def execute(d,out,quick):
    generate(d)
    seed=710291
    rng=random.Random(seed)
    doc=start(seed)
    cmd=[sys.executable,str(ROOT/'uran.py'),'emit-c',str(d/'suite.ur'),'-o',str(d/'suite.c')]
    t=time.perf_counter();sp.run(cmd,check=True)
    doc.update(emit=public_args(cmd),emit_s=time.perf_counter()-t,quick=quick)
    group={}
    for tag,command in [('uran',['gcc','-std=c11',*flags,d/'suite.c','-lm']),('cpp',['g++','-std=c++17',*flags,d/'suite.cpp']),('rust',rust+[d/'suite.rs'])]:
        group[tag]=compile_app(d,tag,command,doc['builds'])
    random_bytes=rng.randbytes(8193)
    for shape,blob in [('random',random_bytes),('runs',b'\0'*2048+b'a'*2048+b'7'*512+b'\xff'*512+random_bytes[5120:])]:
        path=d/'input.bin'
        path.write_bytes(blob)
        jobs=list(enumerate(cases))
        rng.shuffle(jobs)
        for j,(i,(family,name,_,reference)) in enumerate(jobs):
            expected=reference(blob)
            key=shape+'/'+name
            entry=measure(group,[i,str(path)],[expected],rng,1 if quick else 7)
            entry.update(family=family,shape=shape)
            doc['cases'][key]=entry
            if j%10==9:
                print(shape,j+1,name,flush=True)
                out.write_text(json.dumps(doc),encoding='utf8')
if __name__=='__main__':
    if sys.argv[1]=='generate':
        dest=Path(sys.argv[2]);dest.mkdir(exist_ok=True);generate(dest)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            execute(Path(tmp),Path(sys.argv[1]),'--quick' in sys.argv)
