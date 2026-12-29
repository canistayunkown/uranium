"""Differential native tests. All seeds execute in the same process per variant."""
import sys, subprocess, tempfile, os, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import uran
from uranc.optimizer import PASSES
from bench.v2.score import score, summarize

HEADER="""struct Leaf { frost: float, heat: float, charge: float }
fn adjust(z: float) -> float { return z * 0.0625 }
fn main() {
    var grove = batch Leaf(131)
"""
LOOP="""for day in 0..27 {
    each tree in grove { tree.heat += adjust(tree.charge) }
}"""
DIFFERENTIAL="""struct Leaf { frost: float, heat: float, charge: float }
fn adjust(z: float) -> float { return z * 0.0625 }
fn early(edit a: batch Leaf, stop: bool) {
    var scratch = array int(len(a))
    if stop { return }
    each leaf in a { leaf.frost += 1.25 }
}
fn main() {
    for sample in 0..1024 {
        let seed = (sample*7919+97)%100003
        let n = seed%137
        var grove = batch Leaf(n)
        each tree, j in grove {
            tree.heat = float(j%17) - 8.0
            tree.charge = float((seed+j)%53)
        }
        early(edit grove, seed%2 == 0)
        let bias = float(seed%17)
        for day in 3..seed%37 {
            each tree in grove {
                tree.heat += adjust(tree.charge)
                tree.charge -= tree.heat * 0.0078125
            }
            each plant in grove { plant.frost = plant.heat * bias }
        }
        for i in 0..len(grove) {
            print(grove[i].frost)
            print(grove[i].charge)
            print(grove[i].heat)
        }
        print(n)
    }
}"""


class Optimization(unittest.TestCase):
    def native(self,src,opts,data=b''):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/('run.exe' if os.name=='nt' else 'run')
            uran.build(uran.translate(src,**opts)[0],path,native=True)
            p=subprocess.run([str(path)],capture_output=True,input=data,timeout=30)
            return p.returncode,p.stdout,p.stderr

    def test_1024(self):
        ref=self.native(DIFFERENTIAL,dict(disabled=PASSES))
        self.assertEqual(ref[0],0,ref[2])
        for opts in [{},{'width':8},{'width':16,'isolate':True},{'disabled':['local']}]:
            self.assertTrue(self.native(DIFFERENTIAL,opts)==ref,opts)

    def test_traps_and_observers(self):
        for src,stdin,status in [
            (HEADER+"""for t in 0..13 {
                each tree,j in grove { tree.charge = float(100/(j-69)) }
                print(t)
            } }""",b'',2),
            (HEADER+"""let z = read_int()
            for t in 0..3 {
                each tree in grove { tree.heat += 1.0 }
                print(grove[0].heat)
                print(z+t)
            } }""",b'9223372036854775806\n',2),
            (HEADER+"""each a in grove { a.charge = -0.0; a.heat = 1.0/0.0 }
            for t in 0..16 {
                each a in grove { a.frost = a.heat - a.heat; a.charge *= 0.5 }
            }
            print(grove[130].frost)
            print(grove[130].heat)
            print(grove[130].charge) }""",b'',0)]:
            ref=self.native(src,dict(disabled=PASSES),stdin)
            self.assertEqual(ref[0],status)
            self.assertEqual(self.native(src,{},stdin),ref)

    def test_legality(self):
        def code(body,**opts):
            return uran.translate(HEADER+body+'}',**opts)[0]
        self.assertIn('local_',code(LOOP))
        self.assertIn('kernel_',code(LOOP,isolate=True))
        self.assertNotIn('kernel_',code(LOOP,isolate=True,disabled=['kernel']))
        self.assertNotIn('local_',code(LOOP,disabled=['inline']))
        self.assertNotIn('local_',code(LOOP,disabled=['local']))
        self.assertNotIn('local_',code(LOOP,disabled=['schedule']))
        for extra in ('print(day)','let x = read_int()','let now = seconds()','let x = grove[0].heat'):
            self.assertNotIn('local_',code(LOOP[:-1]+extra+'\n}'))
        for other in ('float(day)','float(1/0)','adjust(1.0) + float(9223372036854775807+1)'):
            self.assertNotIn('local_',code(LOOP.replace('adjust(tree.charge)',other)))
        rec='fn recur(a: float) -> float { return recur(a) }\n'
        self.assertNotIn('local_',uran.translate(rec+HEADER+LOOP.replace('adjust','recur')+'}')[0])
        for src in ('for i in 0..len(grove) { print(grove[i].heat) }',
                    'for j in 0..len(grove) { grove[j].heat = 1.0 }'):
            self.assertLess(code(src).count('rt_index('),code(src,disabled=['bounds']).count('rt_index('))
            self.assertEqual(code(src.replace('0..','-1..')).count('rt_index('),2)
        both='each a in grove { a.heat += 1.0 }\neach b in grove { b.charge += b.heat }'
        self.assertLess(code(both).count('for ('),code(both,disabled=['fusion']).count('for ('))
        self.assertEqual(code(both.replace('\n','\nprint(1)\n')).count('for ('),code(both,disabled=['fusion']).count('for ('))
        with self.assertRaises(uran.Problem):
            uran.translate('fn clash(edit a: batch Leaf,b: batch Leaf) {}'+HEADER+'clash(edit grove,grove) }')

    def test_scoring(self):
        def sample(cpp=3.1):
            d={'0.1':[2]*11,'0.2':[1]*11,'C++':[cpp]*11,'Rust':[4]*11}
            return dict(ms=d,required=list(d),valid=True)
        self.assertTrue(score(sample())['pass'])
        self.assertFalse(score(sample(.8))['pass'])
        self.assertFalse(score(sample(2.99999999))['pass'])
        bad=sample()
        bad['valid']=False
        self.assertIsNone(score(bad))
        del bad['ms']['Rust']
        bad['valid']=True
        self.assertIsNone(score(bad))
        self.assertIsNone(summarize({'a':sample()},['a','b']))


    def test_guarded_paths(self):
        grid="""fn main() {
            let side = arg(0, 11)
            var a = array float(121)
            for r in 1..side-1 {
                for c in 1..side-1 {
                    let i = r*side+c
                    a[i] = a[i-side]+a[i+side]+1.0
                }
            }
            print(a[100])
        }"""
        self.assertIn('3037000499', uran.translate(grid)[0])
        self.assertNotIn('3037000499', uran.translate(grid,disabled=['grid'])[0])
        self.assertNotIn('3037000499', uran.translate(grid.replace('i+side','i+2'))[0])
        counter="""fn main() {
            var hits = 9223372036854775806
            for j in 0..3 { if j > 0 { hits += 1 } }
            print(hits)
        }"""
        from unittest.mock import patch
        with patch.dict(os.environ,URAN_TRY_COUNT='1'):
            self.assertIn('INT64_MAX -',uran.translate(counter)[0])
            self.assertNotIn('INT64_MAX -',uran.translate(counter,disabled=['count'])[0])
            self.assertNotIn('INT64_MAX -',uran.translate(counter.replace('+= 1','+= 2'))[0])
            for src in (grid,grid.replace('0, 11','0, 14'),counter):
                self.assertEqual(self.native(src,{}),self.native(src,dict(disabled=PASSES)))

    def test_effect_summaries(self):
        report={}
        uran.translate("""fn checked(x: int) -> int { return 1/x }
            fn cycle(x: int) -> int { return cycle(checked(x)) }
            fn main() { print(1) }""",report=report)
        self.assertEqual(set(report['effects']['m0_cycle']),{'divergence','trap'})
        self.assertIn('output',report['effects']['main'])
        with self.assertRaises(ValueError):
            uran.translate('fn main() {}',width=7)
