from test_rc import ReleaseCandidate as Base,ROOT,app,uran
from uranc.optimizer import PASSES
import unittest,subprocess as sp,sys,os
class Memory(unittest.TestCase):
    setUp=Base.setUp
    build=Base.build

    def test_transfer(self):
        s="""fn samples(n:int)->list {
          var a=list_new()
          var b=list_new()
          for i in 0..n { push(edit a,i); push(edit b,0-i) }
          if n>8 {return b}
          return a
        }
        fn main(){
          var a=samples(10)
          var b=samples(5)
          extend(edit a,b)
          let last=pop(edit a)
          print(or_int(last,-1))
          var c=move(edit a)
          print(size(a));print(size(c));print(item(c,9))
        }"""
        self.assertEqual(self.build(s)()[:2],(0,b'4\n0\n14\n-9\n'))
        for m in ['move','share','sorted_worker']:
            x='fn main(){var l=list_new();push(edit l,2);let ref=item_view(l,0);var target='+m+'(edit l);print(value_of(ref))}'
            self.assertEqual(self.build(x)()[0],2)
        for bad in ['fn f()->list {var a=dictionary();return a} fn main(){}',
            'fn f()->list {var a=list_new();return a} fn main(){let a=f()}',
            'fn main(){var x=list_new();extend(edit x,x)}',
            'fn f()->list {var a=list_new();return a} fn main(){print(f())}',
            'fn main(){var a=list_new();var b=a}']:
            with self.assertRaises(uran.Problem):uran.translate(bad)

    def test_shared(self):
        src="""fn gone()->weak {
            var l=list_new()
            var s=share(edit l)
            var w=downgrade(s)
            return w
        }
        fn make()->shared {
            var l=list_new()
            push(edit l,19)
            var s=share(edit l)
            var other=clone_shared(s)
            return other
        }
        fn main(){
            var w=gone()
            var e=upgrade(w)
            print(live(e))
            var s=make()
            var another=downgrade(s)
            var u=upgrade(another)
            print(shared_item(u,0))
        }"""
        self.assertEqual(self.build(src)()[:2],(0,b'false\n19\n'))
        self.assertNotIn('rt_collect(',uran.translate(src)[0])
        self.assertNotIn('rt_control',uran.translate(app('frequency'))[0])

    def test_graph(self):
        with self.assertRaises(uran.Problem):uran.translate(app('graph'))
        self.assertEqual(self.build(app('graph'),managed=True)()[:2],(0,b'0\n11\n2\nfalse\n'))
        src="""fn main(){
            var g=graph_new()
            var prev=0
            for i in 0..10000 {
                let current=node(edit g,i)
                edge(edit g,current,0,prev)
                unpin(edit g,current)
                prev=current
            }
            pin(edit g,prev)
            print(collect(edit g))
            unpin(edit g,prev)
            print(collect(edit g))
            let fresh=node(edit g,123)
            print(alive(g,prev))
            print(payload(g,prev))
        }"""
        self.assertEqual(self.build(src,managed=True)()[:2],(2,b'0\n10000\nfalse\n'))

    def test_pool(self):
        src="""fn check(n:int)->int{
          for k in 0..8 {
            var a=array int(n+k)
            if k==7 {return a[0]}
            a[0]=32
          }
          return 1
        }
        fn main(){print(check(100));print(check(50000))}"""
        report={}
        code=uran.translate(src,report=report)[0]
        self.assertIn('rt_reuse(&',code)
        self.assertNotIn('rt_reuse(&',uran.translate(src,memory='heap')[0])
        for mode in ('auto','heap','reuse'):
            self.assertEqual(self.build(src,memory=mode)()[1].split(),[b'0',b'0'])
        for src in ['fn main(){var a=arena_new(1);let x=bump_words(edit a,2)}',
                    'fn main(){var a=arena_new(5);print(arena_read(a,1))}',
                    'fn main(){var a=buffer_new();append_byte(edit a,256)}']:
            self.assertEqual(self.build(src)()[0],2)

    def test_apps(self):
        for name,want in [('worker',b'0\n1\n4096\n'),('ownership',b'49\n0\n'),('priority',b'Order:\n4\n6\n9\n'),('regions',b'18\n1\n'),('path',b'18\n')]:
            self.assertEqual(self.build(app(name))()[:2],(0,want),name)
        self.assertEqual(self.build(app('csv'))(ROOT/'examples/data/prices.csv')[:2],(0,b'42\n'))
del Base
