typedef struct {int64_t *a,head,n,cap;} rt_queue;
static rt_queue rt_queue_new(int site){return (rt_queue){0};}
static void rt_close_queue(rt_queue *q){free(q->a);}
static int64_t rt_queue_size(rt_queue *q,int site){return q->n;}
static void rt_room(rt_queue *q,int site){
    if(q->n<q->cap)return;
    if(q->cap>PTRDIFF_MAX/16)rt_fail(site,"Queue too large.");
    int64_t cap=q->cap?2*q->cap:16;
    int64_t *p=rt_alloc(cap,8,site,true);
    for(int64_t i=0;i<q->n;i++)p[i]=q->a[(q->head+i)%q->cap];
    free(q->a);q->a=p;q->cap=cap;q->head=0;
}
static void rt_enqueue(rt_queue *q,int64_t x,int site){
    rt_room(q,site);q->a[(q->head+q->n)%q->cap]=x;q->n++;
}
static void rt_prepend(rt_queue *q,int64_t x,int site){
    rt_room(q,site);q->head=(q->head+q->cap-1)%q->cap;q->a[q->head]=x;q->n++;
}
static rt_parsed rt_dequeue(rt_queue *q,int site){
    if(!q->n)return (rt_parsed){0};
    int64_t x=q->a[q->head];q->head=(q->head+1)%q->cap;q->n--;
    return (rt_parsed){true,x};
}
typedef rt_list rt_heap;
static rt_heap rt_heap_new(int site){return rt_list_new(site);}
static void rt_close_heap(rt_heap *h){rt_close_list(h);}
static void rt_offer(rt_heap *h,int64_t x,int site){
    rt_push(h,x,site);
    int64_t i=h->n-1;
    while(i && h->a[(i-1)/2]>x){h->a[i]=h->a[(i-1)/2];i=(i-1)/2;}
    h->a[i]=x;
}
static rt_parsed rt_poll(rt_heap *h,int site){
    if(!h->n)return (rt_parsed){0};
    int64_t v=h->a[0],x=h->a[--h->n],i=0;
    while(2*i+1<h->n){
        int64_t j=2*i+1;
        if(j+1<h->n && h->a[j+1]<h->a[j])j++;
        if(x<=h->a[j])break;
        h->a[i]=h->a[j];i=j;
    }
    if(h->n)h->a[i]=x;
    return (rt_parsed){true,v};
}
typedef struct {unsigned char *p;size_t n,cap;} rt_buffer;
static rt_buffer rt_buffer_new(int site){return (rt_buffer){0};}
static void rt_close_buffer(rt_buffer *b){free(b->p);}
static int64_t rt_buffer_size(rt_buffer *b,int site){return (int64_t)b->n;}
static void rt_append_text(rt_buffer *b,rt_text t,int site){
    if(!t.size)return;
    if((size_t)t.size>PTRDIFF_MAX-b->n)rt_fail(site,"Byte buffer too large.");
    size_t n=b->n+(size_t)t.size;
    if(n>b->cap){
        size_t cap=b->cap?b->cap:64;
        while(cap<n)cap=cap>PTRDIFF_MAX/2?n:cap*2;
        void *p=realloc(b->p,cap);
        if(!p)rt_fail(site,"Cannot grow byte buffer.");
        b->cap=cap;b->p=p;
    }
    memcpy(b->p+b->n,t.data,(size_t)t.size);b->n=n;
}
static void rt_append_byte(rt_buffer *b,int64_t x,int site){
    if(x<0||x>255)rt_fail(site,"Byte must be between 0 and 255.");
    unsigned char c=(unsigned char)x;
    rt_append_text(b,(rt_text){&c,1},site);
}
static rt_text rt_finish(rt_buffer *b,int site){
    rt_text result={b->p?b->p:rt_alloc(0,1,site,true),(int64_t)b->n};
    *b=(rt_buffer){0};
    return result;
}
