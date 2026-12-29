// Explicitly collected graph. Local positive handles never get reused.
typedef struct rt_vertex {
    int64_t value,edges[2];
    bool marked,root;
    struct rt_vertex *next;
} rt_vertex;
typedef struct {rt_vertex **a;int64_t n,cap;} rt_graph;
static rt_graph rt_graph_new(int site){return (rt_graph){0};}
static void rt_close_graph(rt_graph *g){
    for(int64_t j=0;j<g->n;j++)free(g->a[j]);
    free(g->a);
}
static bool rt_alive(rt_graph *g,int64_t id,int site){return id>0&&id<=g->n&&g->a[id-1];}
static rt_vertex *rt_vertex_at(rt_graph *g,int64_t id,int site){
    if(!rt_alive(g,id,site))rt_fail(site,"Missing graph node. Check alive.");
    return g->a[id-1];
}
static int64_t rt_node(rt_graph *g,int64_t value,int site){
    if(g->n==g->cap){
        if(g->cap>PTRDIFF_MAX/(2*sizeof(rt_vertex*)))rt_fail(site,"Too many graph handles.");
        int64_t n=g->cap?2*g->cap:16;
        void *a=realloc(g->a,(size_t)n*sizeof(rt_vertex*));
        if(!a)rt_fail(site,"Cannot grow graph.");
        g->cap=n;g->a=a;
    }
    rt_vertex *v=rt_alloc(1,sizeof(*v),site,true);
    v->value=value;v->root=true;g->a[g->n++]=v;return g->n;
}
static void rt_edge(rt_graph *g,int64_t id,int64_t slot,int64_t target,int site){
    rt_vertex *v=rt_vertex_at(g,id,site);
    if(target)rt_vertex_at(g,target,site);
    v->edges[rt_index(slot,2,site)]=target;
}
static void rt_pin(rt_graph *g,int64_t id,int site){rt_vertex_at(g,id,site)->root=true;}
static void rt_unpin(rt_graph *g,int64_t id,int site){rt_vertex_at(g,id,site)->root=false;}
static int64_t rt_payload(rt_graph *g,int64_t id,int site){return rt_vertex_at(g,id,site)->value;}
static void rt_mark(rt_vertex **head,rt_vertex *v){
    if(v&&!v->marked){v->marked=true;v->next=*head;*head=v;}
}
static int64_t rt_collect(rt_graph *g,int site){
    rt_vertex *head=NULL;
    for(int64_t j=0;j<g->n;j++)if(g->a[j]&&g->a[j]->root)rt_mark(&head,g->a[j]);
    while(head){
        rt_vertex *v=head;head=v->next;
        for(int j=0;j<2;j++)if(v->edges[j])rt_mark(&head,g->a[v->edges[j]-1]);
    }
    int64_t freed=0;
    for(int64_t j=0;j<g->n;j++){
        rt_vertex *v=g->a[j];
        if(!v)continue;
        if(v->marked)v->marked=false;
        else{free(v);g->a[j]=NULL;freed++;}
    }
    return freed;
}
