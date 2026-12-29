import json,unittest,subprocess as sp,sys,tempfile
from pathlib import Path
from test_rc import ROOT,uran
class Projects(unittest.TestCase):
    def test_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            p=d/'example'
            def call(*args,ok=True):
                result=sp.run([sys.executable,ROOT/'uran.py',*args],cwd=p if p.exists() else d,capture_output=True,timeout=30)
                self.assertEqual(result.returncode==0,ok,result.stderr)
                return result
            self.assertEqual(call('version').stdout.strip(),b'Uranium 1.0.0-rc.1')
            call('new','example')
            src=d/'mathlib.ur'
            src.write_text('pub fn answer()->int{return 7}')
            call('add',src)
            (p/'main.ur').write_text('use mathlib\nfn main(){print(mathlib.answer())}')
            call('check','.')
            current=p/'mathlib.ur'
            self.assertIn('mathlib',json.loads(call('deps').stdout))
            src.write_text('pub fn answer()->int{return 9}')
            self.assertNotEqual(src.read_bytes(),current.read_bytes())
            call('update','mathlib')
            self.assertEqual(current.read_bytes(),src.read_bytes())
            current.write_text('bad')
            self.assertIn(b'Integrity check failed',call('check','.',ok=False).stderr)
            current.write_bytes(src.read_bytes())
            call('remove','mathlib')
            self.assertTrue(current.exists())
            self.assertEqual(json.loads(call('deps').stdout),{})
            call('pack','main.ur','-o','example.zip')
            self.assertTrue((p/'example.zip').exists())
