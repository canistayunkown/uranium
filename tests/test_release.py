import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import uran

DOTS = """struct Dot { x: float, v: float }
fn step(edit dots: batch Dot, a: float) {
    each d in dots {
        d.v += a
        d.x += d.v * 0.125
    }
}
fn simulate(n: int, seed: int, frames: int) {
    var dots = batch Dot(n)
    var cache = array float(n)
    each d, i in dots { d.v = float((i * 71 + seed) % 53) / 8.0 }
    for frame in 0..frames { step(edit dots, -0.25) }
    for i in 0..n { cache[i] = dots[i].x }
    if n == 0 { return }
}
fn main() {
    let n = arg(0, 0)
    let seed = arg(1, 1)
    let frames = arg(2, 1)
    simulate(n, seed, frames)
    var dots = batch Dot(n)
    each d, i in dots { d.v = float((i * 71 + seed) % 53) / 8.0 }
    for frame in 0..frames { step(edit dots, -0.25) }
    for i in 0..n {
        print(dots[i].x)
        print(dots[i].v)
    }
}"""


class Release(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix='uran test ')
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)

    def file(self, name, text):
        path = self.dir / (name + '.ur')
        path.write_text(text, encoding='utf8')
        return path

    def native(self, src, debug=False):
        exe = self.dir / ('app.exe' if os.name == 'nt' else 'app')
        code = uran.translate_file(src)[0] if isinstance(src, Path) else uran.translate(src)[0]
        uran.build(code, exe, debug=debug)
        def launch(*args, data='', status=0):
            r = subprocess.run([str(exe), *map(str,args)], input=data, capture_output=True, encoding='utf8', timeout=10)
            self.assertEqual(r.returncode, status, r.stderr)
            return r.stderr if status else r.stdout
        return launch

    def test_seeded(self):
        for debug in (False, True):
            launch = self.native(DOTS, debug)
            rng = random.Random(411)
            for j in range(100):
                n = [0,1,3,7,8,9,31,32,33,65][j%10]
                seed, frames = rng.randrange(10000), rng.randrange(40)
                expected = []
                for i in range(n):
                    x, v = 0, ((i * 71 + seed) % 53) / 8
                    for _ in range(frames):
                        v -= 0.25
                        x += v * 0.125
                    expected.extend([x, v])
                self.assertEqual(list(map(float, launch(n,seed,frames).splitlines())), expected)

    def test_examples(self):
        for debug in (False, True):
            for filename in ('average','bounce','damage','hello','lander','orbit','scan','stats'):
                src = ROOT / 'examples' / (filename + '.ur')
                result = self.native(src, debug)(data='0\n0\n2\n2\n4\n')
                self.assertTrue(result)
            self.assertEqual(self.native(ROOT/'examples/fleet/main.ur', debug)(), '5\n')
            play = self.native(ROOT/'examples/last-drop/main.ur', debug)
            self.assertTrue(play(data='0\n0\n0\n0\n').endswith('CRASH! Impact speed\n8\n'))
            won = play(data='-1\n5\n0\n0\n2\n2\n4\n')
            self.assertEqual(won.count('Try again.'), 2)
            self.assertTrue(won.endswith('LANDED! Fuel left\n2\n'))

    def test_cleanup_and_forwarding(self):
        self.assertEqual(self.native("""struct R { f: int }
fn read(b: batch R) -> int { return b[0].f }
fn set(edit b: batch R, r: R) { b[0].f = r.f }
fn work(edit b: batch R) -> int {
    var a = array int(2)
    var other = batch R(1)
    set(edit b, R(f: 5))
    if true {
        var flags = array bool(1)
        if not flags[0] { return read(b) + a[0] }
    }
    return 1
}
fn main() { var b = batch R(1); print(work(edit b)) }""")(), '5\n')

    def test_order(self):
        run = self.native("""fn pair(x: int, y: int) -> int { return 10 * x + y }
fn main() {
    var a = array int(read_int())
    a[read_int()] += pair(read_int(), read_int())
    print(a[0])
    print(read_int() - read_int())
    print(true or read_int() == 1)
}""")
        self.assertEqual(run(data='1\n0\n2\n3\n10\n3\n'), '23\n7\ntrue\n')
        for data, msg in [('-1','Negative array'),(str(2**63-1),'Array too large'),
                          ('1\n-1','out of bounds'), ('1\n1','out of bounds')]:
            self.assertIn(msg, run(data=data+'\n', status=2))

    def test_modules(self):
        main = self.file('main','use a\nfn main() { a.f() }')
        self.file('b','use a')
        self.file('a','use b\npub fn f() {}')
        with self.assertRaisesRegex(uran.Problem, 'a -> b -> a'):
            uran.translate_file(main)
        for body, msg in [('fn f() {}','private'), ('fn main() {}','entry'),
                          ('use other','Cannot resolve'), ('pub fn f() { let y = 1 + true }','Expected int')]:
            self.file('a', body)
            with self.assertRaisesRegex(uran.Problem, msg):
                uran.translate_file(main)
        self.file('a','pub fn f() {}')
        with self.assertRaisesRegex(uran.Problem,'Duplicate'):
            uran.translate_file(self.file('main','use a\nuse a\nfn main() {}'))
        with self.assertRaisesRegex(uran.Problem,'Unknown module'):
            uran.translate_file(self.file('main','use a\nfn main() { b.f() }'))

    def test_canonical_escape(self):
        main = self.file('main', 'use a\nfn main() {}')
        actual = Path.resolve
        def redirect(path, *args, **kwargs):
            if path.name == 'a.ur':
                return self.dir.parent/'outside.ur'
            return actual(path, *args, **kwargs)
        with patch.object(Path, 'resolve', redirect), self.assertRaisesRegex(uran.Problem, 'root'):
            uran.translate_file(main)
        with self.assertRaises(uran.Problem):
            uran.translate('use ../outside\nfn main() {}')

    def test_escape(self):
        sub = self.dir/'sub'
        sub.mkdir()
        outside = self.file('outside', 'pub fn f() {}')
        try:
            (sub/'a.ur').symlink_to(outside)
        except OSError:
            self.skipTest("Symbolic link creation unavailable.")
        main = sub/'main.ur'
        main.write_text('use a\nfn main() {}')
        with self.assertRaisesRegex(uran.Problem,'root'):
            uran.translate_file(main)

    def test_rejections(self):
        start = """struct R { x: int, y: int }
fn set(edit b: batch R, i: int) { b[0].x = i }
fn change(edit r: R) { r.x = 1 }
fn main() { var b = batch R(2)
"""
        for body in [
            'set(edit b, len(b))','set(edit b, 1 + b[0].y)','set(b, 2)',
            'let r = R(); change(edit r)', 'let r = R(x: 1)', 'let r = R(x: 1, z: 2)',
            'let r = R(y: 1, y: 2)', 'let c = b', 'each r in b { let copy = r }',
            'each r in b { var a = array int(1) }', 'each r in b { change(edit r) }',
            '} fn bad(b: batch R) { set(edit b, 0)', '} fn bad(r: R) { r.y = 2',
            '} fn bad(b: batch R) { each r in b { r.x = 1 }',
            '} fn bad() -> int { if true { return 1 }',
            'each r in b { r.x = f(1) } } fn f(n: int) -> int { return g(n) } fn g(n: int) -> int { var a = array int(1); return f(n)',
        ]:
            with self.subTest(body=body), self.assertRaises(uran.Problem):
                uran.translate(start + body + '}')

    def test_mutations(self):
        rng = random.Random(17)
        for _ in range(500):
            i = rng.randrange(len(DOTS))
            src = DOTS[:i] + rng.choice(['', '\x00', '😄',')','!','"','[','{']) + DOTS[i+1:]
            try:
                uran.translate(src)
            except uran.Problem:
                pass
        with self.assertRaisesRegex(uran.Problem, 'deep'):
            uran.translate('fn main() { print(' + '('*4000+'1'+')'*4000+') }')
        with patch.dict(os.environ, CC='uran-missing-compiler'):
            with self.assertRaisesRegex(OSError,'Install'):
                uran.find_cc()
