// White-box runtime measurements. No cross-language ratios.
#include "../../runtime/runtime.h"
#include "../../runtime/library.h"
#include "../../runtime/graph.h"
#include "../../runtime/pool.h"
#include <omp.h>
#ifdef _WIN32
#include <malloc.h>
#endif
static const char *rt_location(int site){return "memory probe";}
static volatile int64_t keep;
static void throughput(int threads,int reuse,int seed){
    int64_t check=0;
    int workers=0;
    double start=rt_seconds();
    #pragma omp parallel num_threads(threads) reduction(+:check)
    {
        #pragma omp single
        workers=omp_get_num_threads();
        rt_slot slot={0};
        #pragma omp for schedule(static)
        for(int i=0;i<32768;i++){
            int n=256+((i+seed)&7)*128;
            int64_t *p=reuse?rt_reuse(&slot,n,8,0):rt_alloc(n,8,0,true);
            volatile int64_t *v=p;
            for(int j=0;j<n;j+=64){check+=v[j];v[j]=i+j;check+=v[j];}
            if(reuse)rt_release_slot(&slot);else free(p);
        }
        rt_close_slot(&slot);
    }
    double elapsed=rt_seconds()-start;
    printf("threads,%d,%d,%.9f,%" PRId64 "\n",workers,reuse,elapsed,check);
}
int main(int argc,char **argv){
    int seed=argc>1?atoi(argv[1]):53;
    enum {N=4096};
    int64_t *items[N];
    uint64_t requested=0,usable=0;
    double t=rt_seconds();
    for(int i=0;i<N;i++){
        int n=1+((i*29+seed)%1024);
        items[i]=rt_alloc(n,8,0,true);
        items[i][n-1]=i;
    }
    double end=rt_seconds();
    for(int i=0;i<N;i++){
        int n=1+((i*29+seed)%1024);
        requested+=n*8;
#ifdef _WIN32
        usable+=_msize(items[i]);
#endif
        keep+=items[i][n-1];
    }
    double begin_free=rt_seconds();
    for(int i=0;i<N;i++)free(items[i]);
    double done=rt_seconds();
    printf("batch,%d,%.9f,%.9f,%" PRIu64 ",%" PRIu64 ",%" PRId64 "\n",N,end-t,done-begin_free,requested,usable,keep);
    for(int j=0;j<6;j++){
        int config=(j+seed)%6;
        throughput(1<<(config/2),config%2,seed);
    }
    rt_graph g=rt_graph_new(0);
    int64_t prev=0;
    for(int i=0;i<10000;i++){
        int64_t v=rt_node(&g,i,0);
        rt_edge(&g,v,0,prev,0);
        rt_unpin(&g,v,0);prev=v;
    }
    rt_edge(&g,1,1,prev,0);
    rt_pin(&g,1,0);
    double before=rt_seconds();
    int64_t retained=rt_collect(&g,0);
    double middle=rt_seconds();
    rt_unpin(&g,1,0);
    int64_t released=rt_collect(&g,0);
    double after=rt_seconds();
    printf("graph,%.9f,%.9f,%" PRId64 ",%" PRId64 "\n",middle-before,after-middle,retained,released);
    rt_close_graph(&g);
    return 0;
}
