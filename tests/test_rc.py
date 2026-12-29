import unittest,sys,os,random,subprocess as sp,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import uran
from uranc.optimizer import PASSES

def app(name):return (ROOT/'examples'/(name+'.ur')).read_text(encoding='utf8')

class ReleaseCandidate(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='rc tests ')
        self.addCleanup(temp.cleanup)
        self.d=Path(temp.name)
        self.data=self.d/'測試 Δ input.log'

    def build(self,src,inject=False,**opts):
        dest=self.d/(str(len(list(self.d.iterdir())))+('.exe' if os.name=='nt' else '.bin'))
        code=uran.translate(src,**opts)[0]
        if inject:code='#define URAN_TEST_READ_FAILURE\n'+code
        uran.build(code,dest)
        def run(*args,stdin=b''):
            p=sp.run([dest,*map(str,args)],input=stdin,capture_output=True,timeout=20)
            return p.returncode,p.stdout,p.stderr
        return run

    def test_raw_lines(self):
        launch=self.build(app('search'))
        self.assertEqual(launch()[0],1)
        self.assertEqual(launch(self.data,'')[0],1)
        for data in [b'',b'\n',b'\r\n\nabc\r',b'z'*16383+b'\r\nx\0\xff\nlast',
                     b'x'*500000+b'needle\n\nunclosed',b'\x00\na\r\r\n','雪\ré\n'.encode()]:
            self.data.write_bytes(data)
            for query in ['','x','needle','*','?','雪','é']:
                lines=data.split(b'\n')
                wanted=b''
                for i,line in enumerate(lines,1):
                    if i==len(lines) and not line:continue
                    if i<len(lines):line=line.removesuffix(b'\r')
                    if query.encode() in line:wanted+=str(i).encode()+b':'+line+b'\n'
                self.assertEqual(launch(self.data,query),(0,wanted,b''))
        self.data.write_bytes(b'first\n'+b'a'*20000)
        failed=self.build(app('search'),inject=True)(self.data,'')
        self.assertEqual(failed[:2],(1,b'1:first\n'))
        self.assertIn(b'Read failed',failed[2])

    def test_views(self):
        self.data.write_bytes(b'one\ntwo\n')
        src="""fn main() {
            var r = open_lines(arg_text(0,""))
            let ok = advance(edit r)
            let v = line(r)
            let copy = retain(v)
            let next = advance(edit r)
            print(copy)
            write_line(v)
        }"""
        status,out,err=self.build(src)(self.data)
        self.assertEqual((status,out),(2,b'one\n'))
        self.assertIn(b'Expired line',err)
        for body in [
            'var l=list_new(); push(edit l,3); let r=item_view(l,0); push(edit l,2); print(value_of(r))',
            'var m=dictionary(); put(edit m,7,3); let r=entry_view(m,7); put(edit m,7,4); print(value_of(r))',
            'var l=list_new(); print(item(l,0))','var m=dictionary(); print(value_of(entry_view(m,7)))']:
            self.assertEqual(self.build('fn main(){'+body+'}')()[0],2)
        for body in ['var l=list_new(); let b=l','var l=list_new(); push(l,1)',
            'var l=list_new(); push(edit l,size(l))','var a=open_lines("x"); let v=line(a); print(v)',
            'var m=dictionary(); put(edit m,3,lookup(m,1,0))']:
            with self.assertRaises(uran.Problem):uran.translate('fn main(){'+body+'}')

    def test_growth_parse_cleanup(self):
        src="""fn work(n: int) -> int {
            var m=dictionary()
            var l=list_new()
            for i in 0..n { push(edit l,i); put(edit m,i,i) }
            if n>0 { put(edit m,0,11); return lookup(m,0,0)+item(l,n-1) }
            return 0
        }
        fn main(){ print(work(10000)); print(work(0)) }"""
        self.assertEqual(self.build(src)()[:2],(0,b'10010\n0\n'))
        run=self.build(app('frequency'))
        for name,status in [('keys',0),('invalid',1)]:
            p=ROOT/'tests/fixtures'/name
            self.assertEqual(run(p.with_suffix('.txt'))[:2],(status,p.with_suffix('.expected').read_text().encode()))
        self.data.write_bytes(b'-9223372036854775808\n+9223372036854775807\n-\n\0\n')
        self.assertEqual(run(self.data)[:2],(1,b'-9223372036854775808 1\n9223372036854775807 1\n'))

    def test_index_safety(self):
        source=app('levels')
        off=uran.translate(source)[0]
        self.assertEqual(off,uran.translate(source,experimental=True,disabled=['byte-index'])[0])
        self.assertNotIn('rt_prefix_build',off)
        self.assertNotIn('rt_prefix_build',uran.translate(source,experimental=True,disabled=PASSES)[0])
        rng=random.Random(707)
        for i in range(120):
            limit=f'cut_{i}'
            s=source.replace('limit',limit).replace('samples',f'dataset{i}')
            bad=i%3
            if bad==1:s=s.replace('count += 1','count += '+str(rng.randrange(2,100)))
            if bad==2:s=s.replace('count = 0','count = '+str(rng.randrange(1,200)))
            self.assertEqual('rt_prefix_build' in uran.translate(s,experimental=True)[0],not bad)
        for alt in ['read_int()','arg(q,1)','1 / q','levels[q]+1']:
            s=source.replace('let limit = levels[q]','let limit = '+alt)
            self.assertNotIn('rt_prefix_build',uran.translate(s,experimental=True)[0])
        s=source.replace('let limit = levels[q]','let limit = read_int()').replace('print(t1 - t0)','print(read_int())')
        self.data.write_bytes(bytes(range(256))*32)
        q=self.d/'q';q.write_bytes(b'x'*9)
        for data in [b'1\n'*9+b'42\n',b'0\n1\nbad\n']:
            self.assertEqual(self.build(s)(self.data,q,stdin=data),self.build(s,experimental=True)(self.data,q,stdin=data))

    def test_lookup(self):
        src=app('lookup')
        rng=random.Random(511)
        q=self.d/'q'
        probes=[1,3,55,-1,0,2**63-1,-2**63]*2
        q.write_text('\n'.join(map(str,probes)))
        run=self.build(src,experimental=True,trace=True)
        off=self.build(src,experimental=True,budget=0)
        for keys,tag in [([],b'scan'),([1,1,2],b'scan'),([1,3,1]+[rng.randrange(-3,30) for _ in range(500)],b'table'),
                         ([-2**63,2**63-1]*80,b'scan')]:
            self.data.write_text('\n'.join(map(str,keys)))
            expected=''.join(str(keys.index(k) if k in keys else -1)+'\n' for k in probes).encode()
            self.assertEqual(off(self.data,q),(0,expected,b''))
            status,out,err=run(self.data,q)
            self.assertEqual((status,out),(0,expected))
            self.assertIn(tag,err)
        for stmt in ['push(edit catalog,1)','replace(edit catalog,0,1)','print(1)','let x=read_int()']:
            variant=src.replace('let key = item',stmt+'\n        let key = item')
            self.assertNotIn('rt_first_cached',uran.translate(variant,experimental=True)[0])
        self.assertIn('rt_first_cached',uran.translate(app('directory'),experimental=True)[0])

    def test_updates(self):
        run=self.build(app('alerts'),experimental=True)
        ref=self.build(app('alerts'))
        for n in [0,1,10000]:
            for edits in [0,1,100,1000,5000,10000]:
                args=[n,edits,12,70]
                self.assertEqual(run(*args),ref(*args))


    def test_wide_and_fallback(self):
        s=app('levels')
        self.data.write_bytes(bytes(range(256))*16+b'x'*9)
        q=self.d/'q'
        q.write_bytes(b'\0\1\2\x7f\xfe\xff')
        for budget in [18439,18440]:
            run=self.build(s,experimental=True,policy='wide',trace=True,budget=budget)
            status,out,err=run(self.data,q)
            self.assertEqual(status,0)
            self.assertIn(b'prefix 18440' if budget==18440 else b'scan',err)
            self.assertEqual(list(map(int,out.splitlines()[1:])),
                             [sum(x<y for x in self.data.read_bytes()) for y in q.read_bytes()])
        for mode in ['guard','striped','sample','wide']:
            code=uran.translate(s,experimental=True,policy=mode)[0]
            self.assertIn('rt_prefix_build',code)
        for source in [app('directory'),app('manual'),app('inventory')]:
            run=self.build(source,experimental=True)
            args=[] if source==app('directory') else [ROOT/'examples/data/keys.txt']
            if source==app('manual'):args.append(ROOT/'examples/data/probes.txt')
            status,out,err=run(*args)
            self.assertEqual((status,err),(0,b''))
            if source==app('directory'):
                rooms=[i*7%31 for i in range(200)]
                expected=[rooms.index(x) if x in rooms else -1 for x in range(33)]
            elif source==app('manual'):expected=[0,3,-1,1]
            else:expected=[3]
            self.assertEqual(list(map(int,out.splitlines())),expected)
