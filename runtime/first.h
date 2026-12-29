typedef struct {int64_t *slots,min;uint64_t span;} rt_table;
static rt_table rt_prepare(const rt_list *l,int64_t queries,uint64_t budget){
    if(queries<8 || l->n<64 || budget<8)return (rt_table){0};
    int64_t lo=l->a[0], hi=lo;
    for(int64_t i=1;i<l->n;i++){
        if(l->a[i]<lo)lo=l->a[i];
        if(l->a[i]>hi)hi=l->a[i];
    }
    uint64_t span=(uint64_t)hi-(uint64_t)lo;
    if(span>=65536 || span>=budget/8)return (rt_table){0};
    int64_t *slots=calloc(span+1,8);
    if(!slots)return (rt_table){0};
    for(int64_t i=0;i<l->n;i++){
        uint64_t k=(uint64_t)l->a[i]-(uint64_t)lo;
        if(!slots[k])slots[k]=i+1;
    }
    return (rt_table){slots,lo,span};
}
static inline int64_t rt_first_cached(rt_table p,rt_list *l,int64_t key,int site){
    if(!p.slots)return rt_first_index(l,key,site);
    uint64_t k=(uint64_t)key-(uint64_t)p.min;
    return k>p.span?-1:p.slots[k]-1;
}
