"""Run from the release root. All tool output goes in a temporary directory."""
import os,sys,random,time,platform,json,shutil,tempfile,subprocess as sp
from pathlib import Path
from statistics import median
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'bench/overdrive'))
import timing

def oracle(n,d,seed):
    total=0
    for i in range(2048):
        w=n+(i%4)*d
        bins={}
        for j in range(32):
            k=(37*i+73*j+seed)%w
            bins[k]=bins.get(k,0)+j+1
            total+=bins.get((k+seed)%w,0)+bins[k]
        total+=bins.get((i+seed)%w,0)
    return total

def suite(tmp,out):
    os.environ.update(GOMAXPROCS='1',GOTOOLCHAIN='local',GOPROXY='off',DOTNET_PROCESSOR_COUNT='1',
        DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_CLI_HOME=str(tmp),GOCACHE=str(tmp/'gocache'))
    meta=timing.start(49221)
    meta['skips']={}
    groups={}
    def build(tag,args,launch,exe):
        cmd=list(map(str,args))
        t=time.perf_counter()
        sp.run(cmd,check=True,cwd=tmp,timeout=150,stdout=sp.DEVNULL)
        meta['builds'][tag]=dict(command=timing.public_args(cmd),seconds=time.perf_counter()-t,bytes=exe.stat().st_size)
        groups[tag]=launch
    for name in ['auto','heap']:
        src=tmp/(name+'.c')
        emit=[sys.executable,str(ROOT/'uran.py'),'emit-c',str(HERE/'scratch.ur'),'--memory',name,'-o',str(src)]
        start=time.perf_counter()
        sp.run(emit,check=True)
        gen=time.perf_counter()-start
        for cc in ['gcc','clang']:
            tag='uran-'+cc+'-'+name
            exe=tmp/(tag+'.exe')
            build(tag,[cc,'-std=c11',*timing.flags,src,'-lm','-o',exe],[exe],exe)
            meta['builds'][tag].update(emit=timing.public_args(emit),frontend_s=gen)
    for tag,cmd in [('g++',['g++','-std=c++17',*timing.flags,HERE/'scratch.cpp']),
                    ('clang++',['clang++','-std=c++17',*timing.flags,HERE/'scratch.cpp']),
                    ('rust',[*timing.rust,HERE/'scratch.rs'])]:
        exe=tmp/(tag+'.exe')
        build(tag,[*cmd,'-o',exe],[exe],exe)
    for tag in ['go','java','dotnet']:
        try:
            exe=tmp/(tag+'.exe')
            ver=sp.check_output([tag,'version' if tag=='go' else '--version'],text=True,stderr=sp.STDOUT)
            meta['versions'][tag]=ver.splitlines()[0]
            if tag=='go':
                build(tag,['go','build','-o',exe,HERE/'scratch.go'],[exe],exe)
            if tag=='java':
                build(tag,['javac','-d',tmp,HERE/'Scratch.java'],['java','-XX:ActiveProcessorCount=1','-XX:+UseSerialGC','-cp',tmp,'Scratch'],tmp/'Scratch.class')
            if tag=='dotnet':
                for s in ('Program.cs','Scratch.csproj'):shutil.copyfile(HERE/s,tmp/s)
                (tmp/'NuGet.Config').write_text('<configuration><packageSources><clear /></packageSources></configuration>')
                dll=tmp/'build/Scratch.dll'
                build(tag,['dotnet','build','Scratch.csproj','-c','Release','-o',tmp/'build'],['dotnet',dll],dll)
        except (OSError,sp.SubprocessError) as e:
            meta['skips'][tag]=type(e).__name__
    print('Built',list(groups),'skips',meta['skips'],flush=True)
    rng=random.Random(meta['seed'])
    meta['quick']='--quick' in sys.argv
    for seed in [23,97]:
        for name,n,d in [('tiny',32,0),('steady',4096,0),('mixed',512,2048),('oversize',33000,0)]:
            params=[n,d,seed]
            expected=oracle(*params)
            commands={}
            for tag,launch in groups.items():
                commands[tag]=launch+params
                if not tag.startswith('uran-'):commands[tag+'-reuse']=launch+params+[1]
            data=timing.measure(commands,[],[expected],rng,1 if meta['quick'] else 7)
            data.update(args=params)
            meta['cases'][f'{name}-{seed}']=data
            print(name,seed,flush=True)
            out.write_text(json.dumps(meta),encoding='utf8')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:suite(Path(tmp),Path(sys.argv[1]).resolve())
