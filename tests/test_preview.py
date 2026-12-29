"""Regression and differential tests for Uranium 0.3 preview."""
from pathlib import Path
import os, sys, subprocess, tempfile, unittest, random
ROOT=Path(__file__).absolute().parents[1]
sys.path.insert(0,str(ROOT))
import uran
from uranc.optimizer import PASSES

class NativeCase(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix='uran preview ')
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)

    def compile(self,source,**options):
        record={}
        code,_=uran.translate(source,report=record,**options)
        exe=self.folder/('run'+str(len(list(self.folder.iterdir())))+('.exe' if os.name=='nt' else ''))
        uran.build(code,exe,native=True)
        def call(*args,stdin=b''):
            out=subprocess.run([str(exe),*map(str,args)],input=stdin,capture_output=True,timeout=10)
            return out.returncode,out.stdout.replace(b'\r\n',b'\n'),out.stderr
        call.passes={q['operation'] for q in record['loops']}
        return call

class Preview(NativeCase):
    def test_text(self):
        run=self.compile(r'''fn tag(t: text) -> text { return slice(t,1,len(t)) }
fn main(){
    let message = "xनमस्ते!"
    let result = tag(message)
    print(result)
    print(len(result))
    print(find(message, "!"))
    print(find(message,""))
    print(find(message,"sorry"))
    print(result == "नमस्ते!")
    print(contains(result,"स्ते"))
    print(result != "x")
    print(result[0])
    print(slice(message,1,1))
}''')
        expected=['नमस्ते!','19','19','0','-1','true','true','true','224','']
        self.assertEqual(run(),(0,('\n'.join(expected)+'\n').encode(),b''))

    def test_file_bytes(self):
        path=self.folder/'data bytes.bin'
        src='''fn main() {
    let data = read_file(arg_text(0,"missing"))
    var bins = array int(256)
    for i in 0..len(data) { bins[data[i]] += 1 }
    for i in 0..256 { print(bins[i]) }
    var count = 0
    for i in 0..len(data) {
        if data[i] >= 48 and data[i] <= 57 or data[i] == 255 { count += 1 }
    }
    print(count)
    print(len(data))
}'''
        opt=self.compile(src)
        baseline=self.compile(src,disabled=PASSES)
        self.assertTrue({'histogram','filter'}<=opt.passes)
        for size in [0,1,7,31,32,999,1024,1025,16384,16385,65539]:
            blob=random.Random(size).randbytes(size)
            path.write_bytes(blob)
            ref=[blob.count(bytes([x])) for x in range(256)]
            out=opt(path)
            self.assertEqual(out,baseline(path))
            self.assertEqual(out[0],0)
            self.assertEqual(list(map(int,out[1].split())),ref+[sum(ref[48:58])+ref[255],size])

    def test_file_errors(self):
        for src in ['fn main() { let d = read_file("nonexistent.txt") }',
                    'fn main() { print(slice("a",1,0)) }',
                    'fn main() { let d = "test"; print(d[4]) }',
                    'fn main() { let d = "test"; print(d[-1]) }',
                    'fn main() { print(arg_text(-1,"z")) }']:
            status,_,err=self.compile(src)()
            self.assertEqual(status,2)
            self.assertIn(b'line 1',err)
        for body in ['var x = "str"', 'var x = array text(3)',
                     'let d = "test"; d[0] = 5','if true { let x=read_file("file") }',
                     'print(read_file("file"))','print(contains(4, "s"))',
                     'print("x" + "y")']:
            with self.assertRaises(uran.Problem):
                uran.translate('fn main() { '+body+' }')

    def test_filter_conditions(self):
        src='''struct X { a: float, b: float }
fn main(){
    let n = arg(0,100)
    var list = batch X(n)
    each x,i in list {
        x.a = float((i*37)%107)
        x.b = float(i%13)
    }
    var hits = arg(1,0)
    for i in 0..len(list) {
        if (list[i].a < 11.0 or list[i].b > 4.0) and list[i].a + 5.0 > 9.0 { hits += 1 }
    }
    print(hits)
}'''
        opt=self.compile(src)
        baseline=self.compile(src,disabled=PASSES)
        self.assertIn('filter',opt.passes)
        for n in (0,1,2,5,31,32,33,1024,16001):
            for initial in (-5,2**63-3):
                self.assertEqual(opt(n,initial),baseline(n,initial))
        self.assertEqual(opt(1024,2**63-3)[0],2)

    def test_side_effects_and_counter_reads(self):
        template='''fn main(){
    var v = array int(33)
    var hits = 0
    for i in 0..len(v) {
        if CONDITION { hits += 1 }
    }
    print(hits)
}'''
        for predicate in ('i >= 0 or read_int() == 0','i < 0 and 1 / i == 0',
                          'i >= 0 or v[99] == 1','hits < 3',
                          'i < 0 and 9223372036854775807 + i == 0'):
            src=template.replace('CONDITION',predicate)
            opt=self.compile(src)
            self.assertNotIn('filter',opt.passes)
            self.assertEqual(opt(),self.compile(src,disabled=PASSES)())
        local=template.replace('    var hits = 0','').replace('        if CONDITION','        var hits = 0\n        if i > 0').replace('    print(hits)','')
        self.assertNotIn('filter',self.compile(local).passes)

    def test_signed_bins_and_overflow(self):
        src='''fn main(){
    let n=arg(0,1025)
    var codes = array int(n)
    var freq = array int(16)
    for k in 0..n { codes[k]=(k*11)%101 }
    codes[0]=arg(1,0)
    freq[0]=arg(2,0)
    for k in 0..len(codes) { freq[codes[k]%16] += 1 }
    for k in 0..len(freq) { print(freq[k]) }
}'''
        opt=self.compile(src)
        ref=self.compile(src,disabled=PASSES)
        self.assertIn('histogram',opt.passes)
        for n in (1,63,64,65,1024,4097):
            for val,initial in [(0,0),(31,-13),(-16,2),(-17,1),(-2**63,0),
                                (0,2**63-1),(4,2**63-2),(-9,2**63-1)]:
                self.assertEqual(opt(n,val,initial),ref(n,val,initial))
        self.assertEqual(opt(1025,-17,1)[0],2)
        self.assertEqual(opt(1025,0,2**63-1)[0],2)
        other=src.replace('codes[k]%16','codes[k]%15')
        self.assertNotIn('histogram',self.compile(other).passes)

    def test_line_search(self):
        tool=self.compile((ROOT/'examples/scan.ur').read_text())
        path=self.folder/'test log.txt'
        for data,needle,n in [(b'','x',0),(b'x\nx','x',2),(b'x\n\n','',2),
                              (b'qqx\r\n\x00xx\nz\n','x',2),(b'aaa\naaaaaaa','aa',2)]:
            path.write_bytes(data)
            self.assertEqual(tool(path,needle),(0,f'Matching lines\n{n}\n'.encode(),b''))




class ArrayViews(NativeCase):

    def test_array_views(self):
        code="""fn update(edit nums: array int, source: array int) {
            for i in 0..len(nums) { nums[i] += source[i] }
        }
        fn forward(edit values: array int, src: array int) { update(edit values,src) }
        fn last(buf: array int) -> int { return buf[len(buf)-1] }
        fn main(){
            var a = array int(3)
            var b = array int(3)
            a[2] = 17
            b[2] = 8
            forward(edit a,b)
            print(last(a))
            print(last(b))
        }"""
        self.assertEqual(self.compile(code)(),(0,b'25\n8\n',b''))
        self.assertEqual(self.compile(code.replace('b = array int(3)','b = array int(1)').replace('b[2] = 8','b[0] = 8'))()[0],2)
        for src in [code.replace('forward(edit a,b)','forward(edit a,a)'),
                    code.replace('edit nums:', 'nums:'),
                    code.replace('last(buf: array int)','last(buf: array bool)'),
                    code.replace('forward(edit a,b)','forward(a,b)'),
                    code.replace('edit values:','values:')]:
            with self.assertRaises(uran.Problem):
                uran.translate(src)

    def test_generic_examples(self):
        for filename,expected in [('average',b'62.5\n')]:
            src=(ROOT/'examples'/(filename+'.ur')).read_text()
            self.assertEqual(self.compile(src)(),(0,expected,b''))
            self.assertEqual(self.compile(src,disabled=PASSES)(),(0,expected,b''))

if __name__=='__main__':
    unittest.main()
