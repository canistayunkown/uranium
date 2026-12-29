"""Count allocations including realloc, inject region failure, trap on UB."""
import tempfile,subprocess as sp,sys,os
from pathlib import Path
from test_rc import app,uran,ROOT
prefix=r'''
#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdio.h>
#include <stdlib.h>
static long live=0, calls=0;
static void *tracked_alloc(size_t n){void *p=malloc(n);if(p){live++;calls++;}return p;}
static void *tracked_zero(size_t n,size_t w){void *p=calloc(n,w);if(p){live++;calls++;}return p;}
static void *tracked_resize(void *p,size_t n){
    int empty=p==NULL;void *q=realloc(p,n);
    if(q){live+=empty;calls++;}return q;
}
static void tracked_free(void *p){if(p)live--;free(p);}
static void audit(void){fprintf(stderr,"balance=%ld calls=%ld\n",live,calls);}
__attribute__((constructor)) static void init(void){atexit(audit);}
#define free tracked_free
#define malloc tracked_alloc
#define calloc tracked_zero
#define realloc tracked_resize
'''
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name in ['regions','ownership','priority','graph','worker','path','csv','scratch','failure']:
        src=(ROOT/'bench/memory/scratch.ur').read_text() if name=='scratch' else app('regions' if name=='failure' else name)
        for mode in (['heap','auto'] if name in ('regions','scratch') else ['auto']):
            code=uran.translate(src,managed=True,memory=mode)[0]
            override='#define URAN_REGION_ALLOC(n) NULL\n#define URAN_REGION_FREE(p) free(p)\n' if name=='failure' else ''
            c=d/'check.c';exe=d/'check.exe'
            c.write_text(prefix+override+code,encoding='utf8')
            sp.run(['clang','-std=c11','-O1','-fsanitize=undefined','-fsanitize-trap=undefined',c,'-lm','-o',exe],check=True)
            p=sp.run([exe],cwd=ROOT,capture_output=True)
            expected=2 if name=='failure' else 0
            if p.returncode!=expected or b'balance=0 ' not in p.stderr:raise AssertionError((name,p.returncode,p.stderr))
            print(name,mode,p.stderr.decode().splitlines()[-1],flush=True)
