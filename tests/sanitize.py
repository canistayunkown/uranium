"""Run from the project root with python tests/sanitize.py [--trap]."""
from test_release import DOTS, ROOT, uran
from pathlib import Path
import os
import sys
import tempfile
import subprocess

flags = (['-fsanitize=undefined','-fsanitize-trap=undefined'] if '--trap' in sys.argv
         else ['-fsanitize=address,undefined','-fno-sanitize-recover=all'])
with tempfile.TemporaryDirectory() as d:
    c = Path(d)/'check.c'
    app = Path(d)/('check.exe' if os.name == 'nt' else 'check')
    for name, code, inputs in [
        ('storage', uran.translate(DOTS)[0], [['0'],['1'],['33','451','20']]),
        ('fleet', uran.translate_file(ROOT/'examples/fleet/main.ur')[0], [[]]),
        ('game', uran.translate_file(ROOT/'examples/last-drop/main.ur')[0], [[]]),
        ('motion', uran.translate_file(ROOT/'bench/motion.ur')[0], [['1031','27']]),
        ('search', uran.translate_file(ROOT/'examples/scan.ur')[0], [[str(ROOT/'README.md'),'Uranium']]),
        ('stats', uran.translate_file(ROOT/'examples/stats.ur')[0], [[str(ROOT/'README.md')]]),
        ('suite', uran.translate_file(ROOT/'bench/v2/suite.ur')[0], [['3','4097','9','997','0'],['7','4097','8','41','0']])
    ]:
        c.write_text(code, encoding='utf8')
        subprocess.run([uran.find_cc(),'-std=c11','-O1','-g','-fno-omit-frame-pointer',
                        *flags,str(c),'-lm','-o',str(app)],check=True)
        for args in inputs:
            subprocess.run([str(app),*args], input=b'0\n0\n2\n2\n4\n', stdout=subprocess.DEVNULL,
                           check=True, timeout=15)
        print('PASS', name, *flags)
