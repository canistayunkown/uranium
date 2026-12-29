import unittest
from test_rc import ReleaseCandidate as Base,app

class Directories(unittest.TestCase):
    setUp=Base.setUp
    build=Base.build
    def test_listing(self):
        folder=self.d/'files Δ'
        folder.mkdir()
        run=self.build(app('files'))
        self.assertEqual(run(folder),(0,b'',b''))
        self.assertEqual(run(folder/'missing')[0],1)
        for n in ['data.txt','測試.txt','doc.md']:(folder/n).write_bytes(b'')
        self.assertEqual(sorted(run(folder,'.txt')[1].decode().splitlines()),['data.txt','測試.txt'])
        src="""fn main(){var d=open_dir(arg_text(0,"."));let a=next_entry(edit d)
        let v=entry_name(d);let saved=retain(v);let b=next_entry(edit d)
        print(saved);write_line(v)}"""
        code,out,err=self.build(src)(folder)
        self.assertEqual(code,2)
        self.assertIn(b'Expired',err)
        self.assertIn(out.decode().strip(),[p.name for p in folder.iterdir()])
del Base
