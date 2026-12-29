"""Run from any folder with Python 3.10+. Native tests require GCC or Clang."""
import sys,os,shutil,subprocess as sp
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
def check(*args):
    print('>',*args,flush=True)
    sp.run([sys.executable,*args],check=True)
check('uran.py','doctor')
check('uran.py','test','examples')
check('uran.py','test','stdlib')
check('-m','unittest','discover','-s','tests','-v')
check('tests/lab_checks.py')
flags=[]
if sys.platform=='win32' and '--asan' not in sys.argv:
    print('SKIP Windows ASan and leak checking by default. Use --asan with supported runtimes.')
    if not shutil.which('clang'):
        print('SKIP trap-only UBSan. Install Clang to enable it.')
        sys.exit(0)
    os.environ['CC']='clang'
    flags=['--trap']
else:
    os.environ['ASAN_OPTIONS']='detect_leaks=1'
    check('tests/lab_checks.py','--sanitize')
for script in ['tests/sanitize.py','tests/sanitize_rc.py']:check(script,*flags)

if sys.platform=='win32' and shutil.which('clang'):check('tests/memory_audit.py')
