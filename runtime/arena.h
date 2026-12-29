// A fixed region of zeroed words, addressed by checked offsets.
#ifndef URAN_REGION_ALLOC
#define URAN_REGION_ALLOC(bytes) malloc(bytes)
#define URAN_REGION_FREE(p) free(p)
#endif
typedef struct {int64_t *a,used,n;} rt_arena;
static rt_arena rt_arena_new(int64_t n,int site){
    if(n<0||n>PTRDIFF_MAX/8)rt_fail(site,"Invalid arena size.");
    size_t bytes=(size_t)(n?n:1)*8;
    int64_t *p=URAN_REGION_ALLOC(bytes);
    if(!p)rt_fail(site,"Cannot allocate region.");
    memset(p,0,bytes);
    return (rt_arena){p,0,n};
}
static void rt_close_arena(rt_arena *r){URAN_REGION_FREE(r->a);}
static int64_t rt_arena_left(rt_arena *r,int site){return r->n-r->used;}
static int64_t rt_bump_words(rt_arena *r,int64_t n,int site){
    if(n<0 || n>r->n-r->used)rt_fail(site,"Region exhausted. Check arena_left.");
    int64_t base=r->used;r->used+=n;return base;
}
static int64_t rt_arena_read(rt_arena *r,int64_t i,int site){return r->a[rt_index(i,r->used,site)];}
static void rt_arena_write(rt_arena *r,int64_t i,int64_t v,int site){r->a[rt_index(i,r->used,site)]=v;}
