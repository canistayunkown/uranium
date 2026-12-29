// A single-owner, synchronous handoff. No mutable payload alias crosses the join.
#ifndef _WIN32
#include <pthread.h>
#endif
#ifdef _WIN32
static DWORD WINAPI rt_sort_job(void *arg){
#else
static void *rt_sort_job(void *arg){
#endif
    rt_list *p=arg;
    rt_sort(p,0);
    return 0;
}
static rt_list rt_sorted_worker(rt_list *l,int site){
    rt_list job=rt_move(l,site);
#ifdef _WIN32
    HANDLE worker=CreateThread(NULL,0,rt_sort_job,&job,0,NULL);
    if(worker){
        DWORD status=WaitForSingleObject(worker,INFINITE);
        CloseHandle(worker);
        if(status!=WAIT_OBJECT_0)rt_fail(site,"Worker join failed.");
    }else rt_sort(&job,site);
#else
    pthread_t worker;
    if(pthread_create(&worker,NULL,rt_sort_job,&job)==0){
        if(pthread_join(worker,NULL))rt_fail(site,"Worker join failed.");
    }else rt_sort(&job,site);
#endif
    return job;
}
