// Reuse is per invocation and per source allocation, never a global free list.
typedef struct {void *data; size_t capacity;} rt_slot;
static void rt_close_slot(rt_slot *s){free(s->data);}
static void *rt_reuse(rt_slot *s,int64_t n,size_t width,int site){
    if((uint64_t)n>(uint64_t)PTRDIFF_MAX/width)rt_fail(site,"Array too large.");
    size_t bytes=(n?(size_t)n:1)*width;
    if(bytes>s->capacity){
        free(s->data);
        s->data=rt_alloc(n,width,site,true);
        s->capacity=bytes;
    }else memset(s->data,0,bytes);
    return s->data;
}
static void rt_release_slot(rt_slot *s){
    if(s->capacity>262144){free(s->data);*s=(rt_slot){0};}
}
