import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import uran


def run(src, *args, debug=False, stdin=""):
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / ('program.exe' if os.name == 'nt' else 'program')
        uran.build(uran.translate(src)[0], exe, debug=debug)
        return subprocess.run([str(exe), *map(str, args)], capture_output=True, encoding='utf-8', timeout=8, input=stdin)


def program(body):
    return 'fn main() {\n' + body + '\n}'


BATCH = '''struct Body { x: float, live: bool, id: int }
fn main() {
    var bodies = batch Body(17)
'''


class CompilerTests(unittest.TestCase):
    def output(self, src, *args, debug=False):
        proc = run(src, *args, debug=debug)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout.splitlines()

    def example(self, name):
        return self.output((ROOT/'examples'/(name + '.ur')).read_text(encoding='utf-8'))

    def test_hello(self):
        self.assertEqual(self.example('hello'), ['Hello, Uranium!', '42'])

    def test_damage(self):
        self.assertEqual(self.example('damage'), ['85','70','55'])

    def test_bounce(self):
        h, v = 3.0, 0.0
        dt = 1.0 / 120
        for _ in range(240):
            v -= 9.81 * dt
            h += v * dt
            if h < 0:
                h, v = 0.0, -0.8 * v
        self.assertAlmostEqual(float(self.example('bounce')[-1]), h, places=12)

    def test_utf8_and_escapes(self):
        self.assertEqual(self.output(program(r'print("नमस्ते \"100%\"")')), ['नमस्ते "100%"'])

    def test_precedence_and_short_circuit(self):
        src = program('print(20 - 3 * 2 - 2)\nprint(not false and 2 < 1 or true)\nprint(false and 1 / 0 == 2)')
        self.assertEqual(self.output(src), ['12','true','false'])

    def test_recursive_forward_reference(self):
        src = program('print(fact(10))') + '''
fn fact(n: int) -> int {
    if n == 0 { return 1 }
    else { return n * fact(n - 1) }
}'''
        self.assertEqual(self.output(src), ['3628800'])

    def test_loops_and_bounds_once(self):
        src = program('var limit = 5\nfor i in 0..limit { limit -= 1 }\nwhile limit < 2 { limit += 1 }\nprint(limit)')
        self.assertEqual(self.output(src), ['2'])

    def test_local_record(self):
        src = 'struct Key { value: int }\n' + program('var key = Key()\nprint(key.value)\nkey.value = 12\nprint(key.value)')
        self.assertEqual(self.output(src), ['0','12'])

    def test_scoped_rows_with_index(self):
        src = BATCH + '''
    each b, i in bodies {
        var s = 3
        s += i
        b.id = s
        b.live = i % 2 == 0
        if b.live { b.x = sqrt(float(i)) }
    }
    bodies[0].id += 1
    print(len(bodies))
    print(bodies[0].id)
    print(bodies[16].x)
    print(bodies[15].live)
}'''
        self.assertEqual(self.output(src), ['17','4','4','false'])
        self.assertEqual(self.output(src, debug=True), ['17','4','4','false'])

    def test_zero_length(self):
        src = BATCH.replace('(17)','(0)') + 'each b in bodies { b.x = 1.0 }\nprint(len(bodies)) }'
        self.assertEqual(self.output(src), ['0'])

    def test_args(self):
        self.assertEqual(self.output(program('print(arg(0, 42))\nprint(arg(1, 5))'), -8), ['-8','5'])

    def test_minimum(self):
        self.assertEqual(self.output(program('print(-9223372036854775808)\nprint(-11 / 3)\nprint(-11 % 3)')),
                         [str(-2**63), '-3', '-2'])

    def test_native_matches_python_for_tail_sizes(self):
        src = '''struct Dot { x: float, v: float }
fn main() {
    var dots = batch Dot(arg(0, 0))
    each d, i in dots { d.v = float(i) * 0.25 }
    for frame in 0..25 {
        each d in dots {
            d.v -= 0.125
            d.x += d.v
        }
    }
    for j in 0..len(dots) {
        print(dots[j].x)
        print(dots[j].v)
    }
}'''
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / ('dots.exe' if os.name == 'nt' else 'dots')
            uran.build(uran.translate(src)[0], exe)
            for n in [0,1,3,7,8,9,31,32,33,257]:
                out = subprocess.check_output([str(exe), str(n)], text=True, timeout=8)
                expected = []
                for i in range(n):
                    x,v = 0, i/4
                    for _ in range(25):
                        v -= 0.125
                        x += v
                    expected.extend([x,v])
                self.assertEqual(list(map(float,out.splitlines())), expected)

    def test_runtime_checks(self):
        cases = [
            (program('print(9223372036854775807 + 1)'), 'overflow'),
            (program('print(-9223372036854775808 / -1)'), 'overflow'),
            (program('print(10 % 0)'), 'division by zero'),
            (BATCH + 'print(bodies[17].id) }', 'out of bounds'),
            (BATCH + 'bodies[-1].x = 1.0 }', 'out of bounds'),
            (BATCH.replace('(17)','(-1)') + '}', 'Negative batch'),
            (BATCH.replace('(17)','(9223372036854775807)') + '}', 'Batch too large'),
        ]
        for src, msg in cases:
            with self.subTest(msg=msg):
                p = run(src)
                self.assertEqual(p.returncode, 2)
                self.assertIn(msg, p.stderr)

    def test_diagnostic_location(self):
        with self.assertRaises(uran.Problem) as ctx:
            uran.translate(program('let speed = 1\nprint(speeed)'))
        self.assertEqual((ctx.exception.token.line, ctx.exception.token.col), (3,7))
        self.assertIn("Did you mean 'speed'", str(ctx.exception))

    def test_rejections(self):
        cases = [
            ('', 'main'),
            ('fn main() {', 'close'),
            (program('let x = 0\nx += 1'), 'read-only'),
            (program('let x = 1\nvar x = 2'), 'already in use'),
            (program('print(3.5 + 1)'), 'float'),
            (program('print(9223372036854775808)'), '64 bits'),
            (program('print(3.0 % 1.0)'), 'Remainder'),
            (program('if 1 { print(1) }'), 'bool'),
            (program('for i in 0..4 { i += 1 }'), 'read-only'),
            (program('if true { let x = 3 }\nprint(x)'), 'Unknown variable'),
            (program('print(len(2))'), 'len'),
            (program('return 3'), 'Return'),
            (program('print("oops)'), 'double quote'),
            (program('print(main())'), 'entry point'),
            (program('print(sqrt(2))'), 'float'),
            (program('') + 'fn bad() -> int { if true { return 2 } }', 'every path'),
            (program('') + 'fn bad() -> int { print(2)\nreturn 0 }', 'Print in main'),
            (BATCH + 'each b in bodies { print(b.id) } }', 'Print in main'),
            (BATCH + 'each b in bodies { b.x = bodies[0].x } }', 'current row'),
            (BATCH + 'each b in bodies { b.id = 2.0 } }', 'Expected int'),
            (BATCH + 'var total = 0\neach b in bodies { total += b.id } }', 'independent'),
            (BATCH + 'each b in bodies { b.nowhere = 3 } }', 'Unknown field'),
            (BATCH + 'each b in bodies { each c in bodies { } } }', 'one batch'),
            (BATCH + 'each b in bodies { let timer = seconds() } }', 'seconds'),
            (BATCH + 'each b in bodies { b.x = 1.0 }\nprint(b.x) }', 'Unknown variable'),
        ]
        for src, msg in cases:
            with self.subTest(msg=msg):
                with self.assertRaisesRegex(uran.Problem, msg):
                    uran.translate(src)

    def test_lander(self):
        src = (ROOT/'examples'/'lander.ur').read_text(encoding='utf-8')
        won = run(src, stdin='6\n0\n0\n2\n2\n4\n')
        self.assertEqual(won.returncode, 0)
        self.assertIn('Try again.', won.stdout)
        self.assertEqual(won.stdout.splitlines()[-2:], ['LANDED! Fuel left', '2'])
        lost = run(src, stdin='0\n0\n0\n0\n')
        self.assertEqual(lost.stdout.splitlines()[-2:], ['CRASH! Impact speed', '8'])

    def test_input_errors(self):
        for text in ('', '1 2\n', 'oops\n', '9'*180+'\n'):
            p = run(program('let x = read_int()\nprint(x)'), stdin=text)
            self.assertEqual(p.returncode, 2)
            self.assertIn('line 2', p.stderr)
        with self.assertRaisesRegex(uran.Problem, 'outside each'):
            uran.translate(BATCH + 'each b in bodies { let x = read_int() } }')

    def test_cli_rejects_invalid_source(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'bad.ur'
            p.write_text(program('print(speeed)'), encoding='utf-8')
            proc = subprocess.run([sys.executable,str(ROOT/'uran.py'),'check',str(p)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,1)
            self.assertIn('bad.ur:2:7',proc.stderr)
            self.assertNotIn('Traceback',proc.stderr)

    def test_bench_checksums(self):
        src = (ROOT/'bench'/'motion.ur').read_text(encoding='utf-8')
        from bench.motion import oracle
        out = self.output(src, 1031, 27)
        self.assertEqual(list(map(float, out[1:])), oracle(1031,27))


if __name__ == '__main__':
    unittest.main()
