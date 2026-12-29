import subprocess as sp,sys,tempfile,json,random
from pathlib import Path
from statistics import median
with tempfile.TemporaryDirectory() as temp:
    exe=Path(temp)/'probe.exe'
    cmd=['gcc','-std=c11','-O3','-march=native','-fopenmp',str(Path(__file__).with_suffix('.c')),'-o',str(exe),'-lm']
    sp.run(cmd,check=True)
    orders=list(range(11,41))
    random.Random(101).shuffle(orders)
    doc={'command':[Path(x).name if Path(x).is_absolute() else x for x in cmd],'warmups':2,'samples':[]}
    for seed in orders:
        data=sp.check_output([exe,str(seed)],text=True).splitlines()
        sample={'seed':seed,'threads':{}}
        for l in data:
            tag,*v=l.split(',')
            if tag=='batch':
                n,a,b,req,usable,check=map(float,v)
                assert check==n*(n-1)/2
                sample.update(alloc_per_s=n/a,free_per_s=n/b,requested=req,usable=usable)
            if tag=='threads':
                w,m,t,z=v
                sample['threads'][w+'-'+m]=32768/float(t)
                assert int(z)==sum((i+32*(k-1))*k for i in range(32768) for k in [4+((i+seed)&7)*2])
            if tag=='graph':
                assert v[2:]==['0','10000']
                sample.update(live_ms=float(v[0])*1000,dead_ms=float(v[1])*1000)
        assert len(sample['threads'])==6
        doc['samples'].append(sample)
    rows=doc['samples'][2:]
    for key in ['alloc_per_s','free_per_s','requested','usable','live_ms','dead_ms']:
        print(key,median(r[key] for r in rows))
    print({k:median(r['threads'][k] for r in rows) for k in rows[0]['threads']})
    Path(sys.argv[1]).write_text(json.dumps(doc,indent=2))
