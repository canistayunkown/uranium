"""Exercise generated C under ASan/UBSan or Clang's trap-only fallback."""
import os,subprocess as sp,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import uran
trap='--trap' in sys.argv
flags=['-fsanitize=undefined','-fsanitize-trap=undefined'] if trap else ['-fsanitize=address,undefined','-fno-sanitize-recover=all']
def src(name):return (ROOT/'examples'/(name+'.ur')).read_text(encoding='utf8')
with tempfile.TemporaryDirectory() as folder:
    d=Path(folder)
    c=d/'check.c'
    exe=d/('test.exe' if os.name=='nt' else 'test')
    data=d/'lines'
    data.write_bytes(b'a'*16383+b'\r\n'+bytes(range(256))*1500)
    cat=d/'ids'
    cat.write_bytes(b''.join(str(i%2011).encode()+b'\n' for i in range(10000)))
    for name,s,args,status in [
        ('search',src('search'),[data,''],0),
        ('missing',src('search'),[d/'missing','x'],1),
        ('failed read',src('search'),[data,''],1),
        ('growth',src('frequency'),[cat],0),
        ('table',src('lookup'),[cat,cat],0),
        ('wide',src('levels'),[data,ROOT/'examples/data/keys.txt'],0),
        ('sample',src('levels'),[data,ROOT/'examples/data/keys.txt'],0),
        ('budget',src('levels'),[data,ROOT/'examples/data/keys.txt'],0),
        ('updates',src('alerts'),['10000','5000','12'],0),
        ('return','fn f() -> int { var a=list_new(); push(edit a,12); return item(a,0) } fn main(){print(f())}',[],0),
        ('stale','fn main(){var a=list_new();push(edit a,1);let v=item_view(a,0);push(edit a,2);print(value_of(v))}',[],2),
        ('bounds','fn main(){var a=list_new();print(item(a,-1))}',[],2),
        ('copy','fn main(){var f=open_lines(arg_text(0,""));while advance(edit f){let a=retain(line(f)); print(a)}}',[data],0)]:
        code=uran.translate(s,experimental=True,policy='wide' if name=='wide' else 'sample',budget=0 if name=='budget' else 524288)[0]
        if name=='failed read':code='#define URAN_TEST_READ_FAILURE\n'+code
        c.write_text(code,encoding='utf8')
        sp.run([uran.find_cc(),'-std=c11','-g','-O1','-fno-omit-frame-pointer',*flags,c,'-lm','-o',exe],check=True)
        # Fatal bounds/view errors abort without scope unwinding. Check leaks on all recoverable exits.
        env=dict(os.environ,ASAN_OPTIONS='detect_leaks='+str(int(status!=2)))
        p=sp.run([exe,*args],stdout=sp.DEVNULL,stderr=sp.PIPE,timeout=20,env=env)
        if p.returncode!=status or b'Sanitizer' in p.stderr:raise AssertionError((name,p.returncode,p.stderr))
        print('PASS',name,*flags)
