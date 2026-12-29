"""Compile real Uranium files. Compare every printed answer with direct Python counts."""
import argparse
import operator
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import uran
from uranc.optimizer import PASSES

SRC = (ROOT/'examples/levels.ur').read_text(encoding='utf-8')
OPS = {'<':operator.lt, '<=':operator.le, '==':operator.eq, '!=':operator.ne,
       '>=':operator.ge, '>':operator.gt}
PRED = 'samples[i] < limit'

def check(source, plan=True, disabled=()):
    report={}
    code=uran.translate(source, report=report, experimental=True, disabled=disabled)[0]
    marks=[e for e in report['loops'] if e['operation']=='byte-index']
    if bool(marks)!=plan or ('rt_prefix_build(' in code)!=plan:
        raise AssertionError((plan,marks,source))
    return code

def decline():
    tests=[
        SRC.replace('var count = 0','var count = 1'),
        SRC.replace('count += 1','count += 2'),
        SRC.replace('len(samples) {','len(levels) {'),
        SRC.replace(PRED,'i < limit'),
        SRC.replace(PRED,'samples[i] < count'),
        SRC.replace(PRED,'samples[i] < limit and limit > 0'),
        SRC.replace(PRED,'samples[i] / limit > 0'),
        SRC.replace(PRED,'samples[i] < levels[i]'),
        SRC.replace(PRED,'samples[i] < samples[i]'),
        SRC.replace('count += 1','count += 1\n                print(count)'),
        SRC.replace('let limit = levels[q]','let limit = read_int()'),
        SRC.replace('var count = 0','var count = 0\n        count += 1'),
        SRC.replace('for i in 0..len(samples)','for i in 1..len(samples)'),
        SRC.replace('answers[q] = count','print(count)'),
    ]
    for s in tests:
        check(s,False)
    for flags in [('byte-index',), ('filter',), ('bounds',), PASSES]:
        check(SRC,False,flags)
    print('Passed',len(tests)+4,'negative and switch checks')

def test(d,sanitize):
    exe = d/('app.exe' if os.name=='nt' else 'app')
    datafile, qfile = d/'a data.raw', d/'b query.raw'
    count=0
    def compile_program(s):
        code=check(s)
        if sanitize:
            c=d/'test.c'
            c.write_text(code, encoding='utf8')
            subprocess.run([uran.find_cc(),'-std=c11','-O1','-g','-fno-fast-math',
                '-ffp-contract=off','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                '-fno-omit-frame-pointer','-no-pie',c,'-o',exe,'-lm'],check=True)
        else:
            uran.build(code,exe,native=True)
    def run(values, limits, cmp, arg=None):
        nonlocal count
        datafile.write_bytes(values)
        qfile.write_bytes(limits)
        out=subprocess.check_output([exe,datafile,qfile]+([] if arg is None else [str(arg)]),
                                    text=True, timeout=10)
        got=[int(x) for x in out.splitlines()[1:]]
        expected=[sum(cmp(x,t if arg is None else arg) for x in values) for t in limits]
        if got!=expected:
            raise AssertionError((kind,reverse,len(values),limits,got,expected))
        count+=1
    rng=random.Random(31891)
    Q=bytes([0,1,127,128,254,255,127])
    cases=[(b'',Q),(b'\xff',Q),(b'Uranium\0',Q),(b'\x00'*4096,Q),
           (b'\xff'*4099,Q),(bytes(range(256))*16,bytes(range(256)))]
    for n,q in [(4095,5),(4096,4),(4096,5),(4097,6),(4098,7),(8195,0),(8195,1),
                (8195,3),(8195,8),(16395,19)]:
        cases.append((rng.randbytes(n), rng.randbytes(q)))
    for kind,op in OPS.items():
        for reverse in (False,True):
            cmp=(lambda v,t: op(t,v)) if reverse else op
            cond=f'limit {kind} samples[i]' if reverse else f'samples[i] {kind} limit'
            compile_program(SRC.replace(PRED,cond))
            for data,queries in cases:
                run(data,queries,cmp)
        s=SRC.replace('        let limit = levels[q]\n','')
        s=s.replace('    let t0', '    let limit = arg(2, 0)\n    let t0')
        compile_program(s.replace(PRED, f'samples[i] {kind} limit'))
        for t in [-(2**63),-1,0,1,254,255,256,257,2**63-1]:
            run(bytes(range(256))*17,Q,op,t)
    print('Passed',count,'executions across 18 programs. Sanitizers enabled =',sanitize)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sanitize',action='store_true',help='Linux GCC or Clang with ASan and UBSan')
    opts=parser.parse_args()
    decline()
    with tempfile.TemporaryDirectory(prefix='Uranium lab ') as folder:
        test(Path(folder),opts.sanitize)
