"""Record complete stdout, a kernel clock, wall time and peak working set."""
import subprocess as sp,sys,time,ctypes as c,random,platform,json,os,tempfile
from pathlib import Path
from statistics import median
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
class Memory(c.Structure):
    _fields_=[('cb',c.c_uint32),('faults',c.c_uint32),('peak',c.c_size_t),('other',c.c_size_t*7)]
def run(cmd,answer):
    begin=time.perf_counter()
    with sp.Popen(list(map(str,cmd)),stdout=sp.PIPE,stderr=sp.PIPE) as p:
        out,err=p.communicate(timeout=90)
        elapsed=time.perf_counter()-begin
        peak=None
        if os.name=='nt':
            m=Memory()
            m.cb=c.sizeof(m)
            if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(int(p._handle)),c.byref(m),m.cb):peak=m.peak
    if p.returncode or err:raise RuntimeError((cmd,p.returncode,err[:500]))
    kernel,*lines=out.splitlines()
    if list(map(int,lines))!=answer:raise ValueError((cmd,lines[:4],answer[:4]))
    return [elapsed*1000,float(kernel)*1000,peak]
def measure(group,params,expected,rng,rounds=11):
    keys=list(group)
    samples=[]
    for _ in range(rounds+2):
        rng.shuffle(keys)
        samples.append({k:run(group[k]+list(params),expected) for k in keys})
    return dict(args=public_args(params),expected=expected,rounds=samples,medians={k:[median(x) if None not in x else None for x in zip(*(r[k] for r in samples[2:]))] for k in keys})
def compile_app(d,name,cmd,log):
    dest=d/(name+'.exe')
    cmd=[*map(str,cmd),'-o',str(dest)]
    t=time.perf_counter()
    sp.run(cmd,check=True)
    log[name]=dict(cmd=public_args(cmd),build=time.perf_counter()-t,bytes=dest.stat().st_size)
    return [str(dest)]
def public_args(args):
    return [Path(x).name if isinstance(x,(str,Path)) and Path(x).is_absolute() else x for x in args]

def start(seed):
    return dict(seed=seed,os=platform.platform(),cpu=platform.processor(),warmups=2,units=['wall_ms','kernel_ms','peak_bytes'],builds={},cases={},
                versions={Path(x).name:sp.check_output([x,'--version'],text=True).splitlines()[0].split(' (MinGW')[0] for x in ['gcc','clang','g++','rustc',sys.executable]})
flags=['-O3','-march=native','-fno-fast-math','-ffp-contract=off']
rust=['rustc','--edition=2021','-C','opt-level=3','-C','target-cpu=native','-C','codegen-units=1']
