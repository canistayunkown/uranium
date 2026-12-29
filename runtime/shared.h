// Immutable list snapshot. Counters are local to a serial Uranium execution.
typedef struct {rt_list data;uint64_t strong,weak;} rt_control;
typedef struct {rt_control *p;} rt_shared;
typedef struct {rt_control *p;} rt_weak;
static rt_shared rt_share(rt_list *l,int site){
    rt_control *p=rt_alloc(1,sizeof(*p),site,true);
    p->strong=1;p->data=rt_move(l,site);
    return (rt_shared){p};
}
static rt_shared rt_clone_shared(rt_shared *s,int site){
    if(s->p)rt_bump(&s->p->strong,site);
    return *s;
}
static rt_weak rt_downgrade(rt_shared *s,int site){
    if(s->p)rt_bump(&s->p->weak,site);
    return (rt_weak){s->p};
}
static rt_shared rt_upgrade(rt_weak *w,int site){
    if(!w->p||!w->p->strong)return (rt_shared){0};
    rt_bump(&w->p->strong,site);
    return (rt_shared){w->p};
}
static void rt_close_shared(rt_shared *s){
    if(s->p && !--s->p->strong){
        rt_close_list(&s->p->data);
        if(!s->p->weak)free(s->p);
    }
}
static void rt_close_weak(rt_weak *w){
    if(w->p && !--w->p->weak && !w->p->strong)free(w->p);
}
static bool rt_live(rt_shared *s,int site){return s->p!=NULL;}
static int64_t rt_shared_size(rt_shared *s,int site){
    if(!s->p)rt_fail(site,"Expired owner. Check live first.");
    return s->p->data.n;
}
static int64_t rt_shared_item(rt_shared *s,int64_t i,int site){
    if(!s->p)rt_fail(site,"Expired owner. Check live first.");
    return rt_item(&s->p->data,i,site);
}
