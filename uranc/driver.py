"""Uranium 1.0.0-rc.1 native compiler."""
import argparse
import json
from .optimizer import PASSES
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


from .diagnostics import Problem, diagnostic
from .checker import translate, translate_file

def find_cc():
    choices = [os.environ['CC']] if os.getenv('CC') else ['gcc', 'clang']
    for name in choices:
        if shutil.which(name):
            return name
    raise OSError('Install GCC or Clang and put it on PATH, or set CC to its executable path.')


def build(code, destination, native=False, debug=False, report=None, threads=1):
    flags = ['-std=c11', '-O0' if debug else '-O3', '-fno-fast-math', '-ffp-contract=off']
    if threads>1:
        flags+=['-fopenmp',f'-DRT_THREADS={threads}']
    if debug:
        flags += ['-g']
    if native:
        flags += ['-march=native']
    if report:
        if 'clang' in subprocess.check_output([find_cc(), '--version']).decode(errors='replace').lower():
            flags += ['-Rpass=loop-vectorize', '-Rpass-missed=loop-vectorize']
        else:
            flags += [f'-fopt-info-vec-all={Path(report).absolute()}']
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / 'out.c'
        source.write_text(code, encoding='utf-8')
        dest=Path(destination).absolute()
        # Older Windows linkers can lose non-ANSI characters in output names.
        target=Path(folder)/'linked.exe' if os.name=='nt' and not str(dest).isascii() else dest
        proc = subprocess.run([find_cc(), *flags, str(source), '-o', str(target), '-lm'],
                              check=True, stderr=subprocess.PIPE if report else None)
        if target!=dest:
            with target.open('rb') as src, dest.open('xb') as out:
                shutil.copyfileobj(src,out)
        if report and proc.stderr:
            with Path(report).open('ab') as f:
                f.write(proc.stderr)


EXE = 'app.exe' if os.name == 'nt' else 'app'


def explain(code, opts):
    opts.settings['report']['backend'] = dict(remarks=[], mapping='generated C lines')
    try:
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder)/'vector.txt'
            build(code, Path(folder)/EXE, opts.native, opts.debug, log,opts.threads)
            remarks = [line for line in log.read_text(errors='replace').splitlines()
                       if 'loop' in line and 'vectoriz' in line and ('optimized:' in line or 'missed:' in line or 'remark:' in line)]
            if remarks:
                print('Backend evidence (line numbers in emit-c):')
                for line in dict.fromkeys(remarks):
                    cleaned = 'out.c:' + line.split('out.c:',1)[-1] if 'out.c:' in line else line
                    print(cleaned)
                    opts.settings['report']['backend']['remarks'].append(cleaned)
            else:
                print('No backend loop vectorization evidence available.')
    except (OSError, subprocess.SubprocessError) as e:
        print('Backend evidence unavailable.', e)


def fixtures(path, opts):
    files = sorted(path.rglob('*.out')) if path.is_dir() else [path.with_suffix('.out')]
    if not files:
        raise ValueError('Add a .out file beside a .ur entry point.')
    for expected in files:
        src = expected.with_suffix('.ur')
        data = src.with_suffix('.in')
        code, _ = translate_file(src, **opts.settings)
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)/EXE
            build(code, app, opts.native, opts.debug,threads=opts.threads)
            proc = subprocess.run([str(app)], input=data.read_text(encoding='utf8') if data.exists() else '',
                                  capture_output=True, encoding='utf8', timeout=15)
            want = expected.read_text(encoding='utf8')
            if proc.returncode or proc.stdout != want:
                raise ValueError(f'{src} failed ({proc.returncode}). {proc.stderr} Expected {want!r}, got {proc.stdout!r}')
            print('PASS', src)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='backslashreplace')
    from . import project as package
    cli = argparse.ArgumentParser(prog='Uran',description=__doc__,epilog='Try Uran new demo, then Uran run demo/main.ur. Use -- before program arguments.')
    cli.add_argument('action', choices=['check', 'explain', 'emit-c', 'build', 'run', 'doctor', 'new', 'test','fmt','lint','doc','ir','pack','lsp','version','help','init','add','update','remove','deps','profile','bench'])
    cli.add_argument('source', type=Path, nargs='?')
    cli.add_argument('-o', '--output', type=Path, help='New file for build or emit-c')
    cli.add_argument('--native', action='store_true', help='Optimize for the build CPU')
    cli.add_argument('--debug', action='store_true', help='Build with -O0 -g')
    cli.add_argument('--baseline', action='store_true')
    cli.add_argument('--disable', action='append', choices=PASSES, default=[])
    cli.add_argument('--width', type=int, choices=[8,16,32], default=0)
    cli.add_argument('--isolate', action='store_true')
    cli.add_argument('--report', type=Path)
    cli.add_argument('--experimental',action='store_true',help='Enable guarded indexes and live counts')
    cli.add_argument('--trace-plans',action='store_true',help='Trace choices to standard error')
    cli.add_argument('--scratch',type=int,default=524288,help='Index budget in bytes, 0 through 524288')
    cli.add_argument('--policy',choices=['sample','guard','striped','wide'],default='sample')
    cli.add_argument('--memory',choices=['auto','heap','reuse'],default='auto')
    cli.add_argument('--managed',action='store_true',help='Allow experimental graph objects')
    cli.add_argument('--threads',type=int,default=1,help='OpenMP worker limit for independent each loops')
    cli.add_argument('--cc',choices=['gcc','clang'])
    argv = sys.argv[1:]
    split = argv.index('--') if '--' in argv else len(argv)
    opts = cli.parse_args(argv[:split])
    if opts.action=='help':cli.print_help();return 0
    if opts.action=='version':print('Uranium',package.VERSION);return 0
    if not 1<=opts.threads<=64:cli.error('Choose 1 through 64 threads.')
    if opts.cc:os.environ['CC']=opts.cc
    if opts.action=='lsp':
        from .tools import serve
        serve()
        return 0
    record = {}
    opts.settings = dict(disabled=PASSES if opts.baseline or opts.debug else opts.disable,
                         width=opts.width, isolate=opts.isolate,report=record, experimental=opts.experimental,
                         trace=opts.trace_plans,budget=opts.scratch,policy=opts.policy,memory=opts.memory,managed=opts.managed)
    args = argv[split+1:]
    if args and opts.action not in ('run','bench'):
        cli.error('Only run accepts program arguments after --.')
    if opts.output and opts.action not in ('build', 'emit-c','ir','fmt','doc','lint','pack'):
        cli.error('Use -o with build or emit-c.')
    try:
        if opts.action=='init':
            package.init(opts.source or Path.cwd())
            return 0
        if opts.action in ('add','remove','update','deps'):
            package.modify(opts.action,opts.source)
            return 0
        if opts.action == 'doctor':
            print('Python', sys.version.split()[0])
            cc = find_cc()
            print(subprocess.check_output([cc, '--version'], text=True).splitlines()[0])
            with tempfile.TemporaryDirectory() as folder:
                app = Path(folder)/EXE
                build(translate('fn main() { print(42) }')[0], app)
                if subprocess.check_output([str(app)], text=True).strip() != '42':
                    raise ValueError('Check compiler and runtime installation.')
            print('Native compile and execution passed.')
            return 0
        if opts.action == 'test':
            fixtures(opts.source or Path.cwd(), opts)
            return 0
        if not opts.source:
            cli.error('Supply a project directory for new or a .ur source file.')
        if opts.action == 'new':
            opts.source.mkdir(parents=True, exist_ok=False)
            package.init(opts.source)
            print('Created', opts.source/'main.ur')
            return 0
        if opts.source.is_dir():opts.source=opts.source/'main.ur'
        code, notes = translate_file(opts.source, **opts.settings)
        if opts.action=='bench':
            import time,statistics
            with tempfile.TemporaryDirectory() as folder:
                binary=Path(folder)/EXE
                build(code,binary,opts.native,opts.debug,threads=opts.threads)
                samples=[]
                for i in range(11):
                    start=time.perf_counter()
                    r=subprocess.run([str(binary),*args],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,check=True)
                    if i>=2:samples.append((time.perf_counter()-start)*1000)
                print(json.dumps(dict(wall_ms=samples,median_ms=statistics.median(samples))))
            return 0
        if opts.action=='profile':opts.action='explain'
        if opts.action in ('fmt','doc','lint','ir','pack'):
            from .tools import tools
            tools(opts,code,notes)
            return 0
        def write_report():
            with opts.report.open('x',encoding='utf8') as f:
                json.dump(record,f,indent=2)
        if opts.report and opts.action!='explain':
            write_report()
        if opts.action in ('check', 'explain'):
            print('Check passed.')
            if opts.action == 'explain':
                for note in notes:
                    print(note)
                explain(code, opts)
                if opts.report:
                    write_report()
        elif opts.action == 'emit-c':
            if opts.output:
                with opts.output.open('x', encoding='utf-8') as out:
                    out.write(code)
            else:
                print(code, end='')
        elif opts.action == 'build':
            out = opts.output or opts.source.with_suffix('.exe' if os.name == 'nt' else '')
            if out.exists() or out.is_symlink():
                raise FileExistsError(f'{out} exists. Choose a new name with -o.')
            build(code, out, opts.native, opts.debug,threads=opts.threads)
            print('Built', out)
        else:
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / ('app.exe' if os.name == 'nt' else 'app')
                build(code, out, opts.native, opts.debug,threads=opts.threads)
                return subprocess.run([str(out), *args]).returncode
        return 0
    except Problem as e:
        print(diagnostic(e), file=sys.stderr)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(e, file=sys.stderr)
    return 1
