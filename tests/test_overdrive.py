import io,json,unittest,subprocess as sp,sys,random,copy
from test_rc import ReleaseCandidate as Base,ROOT,app,uran
from uranc.optimizer import PASSES
from uranc.semantic import verify
from uranc.tools import format_text,serve
from uranc.source import parsed
import tempfile
from pathlib import Path

class Overdrive(unittest.TestCase):
    setUp=Base.setUp
    build=Base.build

    def test_ssa_and_stack(self):
        source='fn main(){var a=array int(32);for i in 0..32 {a[i]=i*2+3};print(a[31])}'
        report={}
        code=uran.translate(source,report=report)[0]
        self.assertIn('[32] = {0}',code)
        self.assertTrue(any(e['operation']=='interval' for e in report['loops']))
        self.assertEqual(self.build(source)()[:2],(0,b'65\r\n' if sys.platform=='win32' else b'65\n'))
        verify(report['ssa'])
        damaged=copy.deepcopy(report['ssa'])
        damaged[0]['region']['ops'][0]['uses']=['r_bad']
        with self.assertRaises(ValueError):verify(damaged)
        damaged=copy.deepcopy(report['ssa'])
        damaged[0]['region']['ops'][-1]['in']='%bad'
        with self.assertRaises(ValueError):verify(damaged)
        for bad in ['var a=array int(1);print(a[1])','let n=9223372036854775807;print(n+1)',
                    'var n=0;for i in 0..2 {n=9223372036854775807;print(n+1)}']:
            s='fn main(){'+bad+'}'
            r=self.build(s)()
            self.assertEqual(r[0],2)
            self.assertEqual(r,self.build(s,disabled=PASSES)())

    def test_properties(self):
        rng=random.Random(934951)
        for iteration in range(5):
            body=[]
            answers=[]
            for _ in range(35):
                n,k,j=[rng.randint(1,41) for _ in range(3)]
                body.append('{var s=0;for i in 0..'+str(n)+' {s+=(i*'+str(k)+'+'+str(j)+')%23};print(s)}')
                answers.append(sum((i*k+j)%23 for i in range(n)))
            src='fn main(){'+';'.join('if true '+b for b in body)+'}'
            a=self.build(src)()
            self.assertEqual(a,self.build(src,disabled=PASSES)())
            self.assertEqual(list(map(int,a[1].split())),answers)
        for i in range(300):
            src='fn main(){let x='+''.join(rng.choices('x1234a-,*/)(][{.',k=rng.randrange(1,25)))+'}'
            try:uran.translate(src)
            except uran.Problem:pass

    def test_raw_search(self):
        rng=random.Random(91)
        find=self.build(app('search'))
        for n in [0,1,16,63,64,65,256,511,512,513,1025,16383,16384,100012]:
            lines=[b'a'*n+b'b',b'a'*n,b'\0'+rng.randbytes(n).replace(b'\n',b'.')+b'abc',b'',b'aab']
            self.data.write_bytes(b'\r\n'.join(lines))
            for q in ('','aa','ab','abc','aaaab','a'*65+'b','a'*510+'b'):
                expected=b''.join(str(j).encode()+b':'+x+b'\n' for j,x in enumerate(lines,1) if q.encode() in x)
                self.assertEqual(find(self.data,q),(0,expected,b''))

    def test_library(self):
        s="""fn main(){
            var m=dictionary()
            var a=list_new()
            reserve(edit a,3000)
            for i in 0..3000 {put(edit m,i*65536,i);push(edit a,3000-i)}
            reserve_keys(edit m,8000)
            for i in 0..3000 {print(lookup(m,i*65536,0-1))}
            put(edit m,0,91)
            print(key_count(m))
            print(or_int(get_key(m,0),0))
            sort(edit a)
            sort(edit a)
            print(lower_bound(a,7))
            print(or_int(get_item(a,9000),-1))
            print(or_int(utf8_length("Δ🌿"),0))
            print(or_int(utf8_length(slice("Δ",0,1)),0-1))
            print(hypot(3.0,4.0))
        }"""
        result=self.build(s)()
        self.assertEqual(list(map(int,result[1].split())),list(range(3000))+[3000,91,6,-1,2,-1,5])
        self.assertEqual(self.build(app('summary'))()[:2],(0,b'up\n6\n9\n9\n'))
        for bad in ['var a=list_new();push(edit a,2);push(edit a,1);print(lower_bound(a,2))',
                    'var a=list_new();push(edit a,1);let v=item_view(a,0);sort(edit a);print(value_of(v))']:
            self.assertEqual(self.build('fn main(){'+bad+'}')()[0],2)

    def test_functions(self):
        s="""fn larger[T](a:T,b:T)->T {if a>b {return a};return b}
        fn main(){var x=3;let f=fn(x0:int){return x0*2+x};x=8;let g=f;print(g(5));print(larger(1.25,3.5));print(larger(4,3))}"""
        self.assertEqual(self.build(s)()[1].split(),[b'13',b'3.5',b'4'])
        for bad in [s.replace('larger(4,3)','larger(4,3.5)'),s.replace('x0*2+x','read_int()'),
                    app('summary').replace('Up { print("up") }',''),
                    app('summary').replace('Down {','Up {')]:
            with self.assertRaises(uran.Problem):uran.translate(bad)

    def test_editor(self):
        src=app('summary')
        self.assertEqual(format_text(format_text(src)),format_text(src))
        parsed.cache_clear()
        uran.translate(src);uran.translate(src)
        self.assertGreater(parsed.cache_info().hits,0)
        req=dict(jsonrpc='2.0',method='textDocument/didOpen',params=dict(textDocument=dict(uri=self.data.as_uri(),text='fn main(){ print(oops) }')))
        content=json.dumps(req).encode()
        out=io.BytesIO()
        serve(io.BytesIO(b'Content-Length: %d\r\n\r\n'%len(content)+content),out)
        self.assertIn(b'oops',out.getvalue())
del Base
