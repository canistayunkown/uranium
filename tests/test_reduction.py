import unittest
from test_rc import ReleaseCandidate as Base,uran
from uranc.optimizer import PASSES

class Reductions(unittest.TestCase):
    setUp=Base.setUp
    build=Base.build
    def test_guard(self):
        s="""fn main(){
            let data=read_file(arg_text(0,""))
            var total=arg(1,0)
            for i in 0..len(data) {total+=data[i]*data[i]}
            print(total)
        }"""
        report={}
        code=uran.translate(s,report=report)[0]
        self.assertTrue(any(e['operation']=='reduction' for e in report['loops']))
        self.assertIn('INT64_MAX / INT64_C(65025)',code)
        fast=self.build(s)
        slow=self.build(s,disabled=PASSES)
        for b in (b'',bytes(range(256)),b'\0'*70,b'\xff'*513):
            self.data.write_bytes(b)
            for n in (0,-2**63,2**63-1,2**63-1-65025):
                ans=fast(self.data,n)
                self.assertEqual(ans,slow(self.data,n))
                z=n+sum(x*x for x in b)
                if z<2**63:self.assertEqual(int(ans[1]),z)
                else:self.assertEqual(ans[0],2)
        for expr in ['read_int()','data[i]-128','data[i]+total','1/i','data[i]+read_int()']:
            report={}
            uran.translate(s.replace('data[i]*data[i]',expr),report=report)
            self.assertFalse(any(e['operation']=='reduction' for e in report['loops']))
del Base
