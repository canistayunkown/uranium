// Scoped line readers, checked borrowed views and growable integer collections.
static int rt_status;
static int64_t rt_arg_count(int site) {return rt_argc-1;}
static void rt_warn(rt_text x,int site){fwrite(x.data,1,x.size,stderr); fputc('\n',stderr);}
static void rt_status_code(int64_t code,int site){
    if(code<0||code>255)rt_fail(site,"Choose status 0 through 255.");
    rt_status=(int)code;
}
static void rt_write_int(int64_t n,int site){printf("%" PRId64,n);}
static void rt_write_text(rt_text s,int site){fwrite(s.data,1,s.size,stdout);}
typedef struct {
    FILE *f;
    unsigned char *buf,*line,*borrowed;
    size_t at,end,used,cap;
    int64_t number;
    uint64_t version;
    bool error,current;
} rt_reader;
typedef struct {rt_reader *reader; uint64_t version;} rt_view;
static rt_reader rt_open_lines(rt_text name,int site){
    rt_reader r={0};
    if(name.size<=0 || name.size>=PTRDIFF_MAX || memchr(name.data,0,name.size))return r;
    char *path=malloc(name.size+1);
    if(!path)return r;
    memcpy(path,name.data,name.size);
    path[name.size]=0;
    r.f=rt_open_binary(path);
    free(path);
    if(r.f && !(r.buf=malloc(16384))){fclose(r.f);r.f=NULL;}
    return r;
}
static void rt_close_reader(rt_reader *r){
    if(r->f)fclose(r->f);
    free(r->buf);free(r->line);
}
static bool rt_opened(rt_reader *r,int site){return r->f!=NULL;}
static bool rt_failed(rt_reader *r,int site){return !r->f || r->error;}
static int64_t rt_line_number(rt_reader *r,int site){return r->number;}
static bool rt_advance(rt_reader *r,int site){
    r->current=false;
    if(!r->f||r->error)return false;
    if(r->version==UINT64_MAX)goto failed;
    ++r->version;
    r->used=0;r->borrowed=NULL;
    for(;;){
        if(r->at==r->end){
            r->at=0;
            r->end=fread(r->buf,1,16384,r->f);
#ifdef URAN_TEST_READ_FAILURE
            if(r->number>0) goto failed;
#endif
            if(!r->end){
                if(ferror(r->f))goto failed;
                if(!r->used)return false;
                break;
            }
        }
        unsigned char *p=r->buf+r->at;
        size_t left=r->end-r->at;
        unsigned char *e=memchr(p,10,left);
        size_t chunk=e?(size_t)(e-p):left;
        if(e && !r->used){
            r->borrowed=p;
            r->used=chunk;
            if(chunk && p[chunk-1]==13)--r->used;
            r->at+=chunk+1;
            break;
        }
        if(chunk>PTRDIFF_MAX-r->used)goto failed;
        size_t need=r->used+chunk;
        if(need>r->cap){
            size_t cap=r->cap?r->cap:256;
            while(cap<need)cap=cap>PTRDIFF_MAX/2?need:cap*2;
            void *next=realloc(r->line,cap);
            if(!next)goto failed;
            r->line=next;r->cap=cap;
        }
        if(chunk)memcpy(r->line+r->used,p,chunk);
        r->used=need;r->at+=chunk;
        if(e){
            ++r->at;
            if(r->used && r->line[r->used-1]==13)--r->used;
            break;
        }
    }
    if(r->number==INT64_MAX)goto failed;
    ++r->number;r->current=true;return true;
failed:
    r->error=true;return false;
}
static rt_view rt_line(rt_reader *r,int site){
    if(!r->current)rt_fail(site,"Call advance successfully before line.");
    return (rt_view){r,r->version};
}
static rt_text rt_span(rt_view v,int site){
    rt_reader *r=v.reader;
    if(!r->current||v.version!=r->version)rt_fail(site,"Expired line. Use retain before advance.");
    return (rt_text){r->borrowed?r->borrowed:r->used?r->line:(const unsigned char*)"",r->used};
}
static rt_text rt_retain(rt_view v,int site){
    rt_text s=rt_span(v,site);
    void *b=rt_alloc(s.size,1,site,true);
    memcpy(b,s.data,s.size);
    return (rt_text){b,s.size};
}
static int64_t rt_byte_at(rt_view v,int64_t i,int site){
    rt_text s=rt_span(v,site);
    return s.data[rt_index(i,s.size,site)];
}
static int64_t rt_byte_count(rt_view v,int site){return rt_span(v,site).size;}
static bool rt_has_bytes(rt_view v,rt_text q,int site){return rt_find(rt_span(v,site),q)>=0;}
static void rt_write_line(rt_view v,int site){rt_print_text(rt_span(v,site));}
typedef struct {bool ok;int64_t value;} rt_parsed;
static rt_parsed rt_parse_int(rt_text s,int site){
    bool neg=s.size && s.data[0]=='-';
    int64_t i=neg || (s.size && s.data[0]=='+');
    uint64_t x=0,limit=(uint64_t)INT64_MAX+neg;
    if(i==s.size)return (rt_parsed){0};
    for(;i<s.size;i++){
        unsigned d=s.data[i]-'0';
        if(d>9||x>(limit-d)/10)return (rt_parsed){0};
        x=x*10+d;
    }
    return (rt_parsed){true,x>INT64_MAX?INT64_MIN:neg?-(int64_t)x:(int64_t)x};
}
static rt_parsed rt_parse_line(rt_view v,int site){return rt_parse_int(rt_span(v,site),site);}
static bool rt_valid_int(rt_parsed x,int site){return x.ok;}
static int64_t rt_or_int(rt_parsed x,int64_t fallback,int site){return x.ok?x.value:fallback;}

typedef struct {uint64_t *epoch,version;int64_t value;} rt_ref;
static int64_t rt_value_of(rt_ref x,int site){
    if(*x.epoch!=x.version)rt_fail(site,"Expired collection view. Fetch it again.");
    return x.value;
}
static void rt_bump(uint64_t *v,int site){
    if(*v==UINT64_MAX)rt_fail(site,"Too many mutations.");
    ++*v;
}
typedef struct {
    int64_t *a,n,cap;
    uint64_t version;
    bool cached,sorted;
    int64_t limit,hits;
} rt_list;
static rt_list rt_list_new(int site){return (rt_list){0};}
static void rt_close_list(rt_list *l){free(l->a);}
static int64_t rt_size(rt_list *l,int site){return l->n;}
static void rt_push(rt_list *l,int64_t x,int site){
    if(l->n==l->cap){
        if(l->cap>PTRDIFF_MAX/16)rt_fail(site,"List too large.");
        int64_t cap=l->cap?l->cap*2:16;
        void *a=realloc(l->a,8*cap);
        if(!a)rt_fail(site,"Cannot grow list.");
        l->a=a;l->cap=cap;
    }
    rt_bump(&l->version,site);
    l->sorted=false;l->a[l->n++]=x;l->cached=false;
}
static int64_t rt_item(rt_list *l,int64_t j,int site){return l->a[rt_index(j,l->n,site)];}
static rt_ref rt_item_view(rt_list *l,int64_t j,int site){return (rt_ref){&l->version,l->version,rt_item(l,j,site)};}
static void rt_replace(rt_list *l,int64_t j,int64_t x,int site){
    int64_t old=rt_item(l,j,site);
    rt_bump(&l->version,site);
    l->sorted=false;l->a[j]=x;
    if(l->cached)l->hits+=(x<l->limit)-(old<l->limit);
}
static int64_t rt_first_index(rt_list *l,int64_t key,int site){
    for(int64_t i=0;i<l->n;i++)if(l->a[i]==key)return i;
    return -1;
}
static int64_t rt_below(rt_list *l,int64_t limit,int site){
#ifdef RT_MAINTAIN
    if(l->cached && l->limit==limit){
#ifdef RT_TRACE
        fprintf(stderr,"below %s: tracked count\n",rt_location(site));
#endif
        return l->hits;
    }
#endif
#ifdef RT_TRACE
    fprintf(stderr,"below %s: scan\n",rt_location(site));
#endif
    int64_t count=0;
    for(int64_t i=0;i<l->n;i++)count+=l->a[i]<limit;
#ifdef RT_MAINTAIN
    l->hits=count;l->limit=limit;l->cached=true;
#endif
    return count;
}
static void rt_edit_batch(rt_list *l,int64_t changes,int site){
    if(changes<0)rt_fail(site,"Negative edit count.");
    if(changes>l->n/10)l->cached=false;
}
// 16 slots per group. Zero metadata means empty. No tombstones or deletion.
#ifdef __SSE2__
#include <emmintrin.h>
#endif
typedef struct {int64_t key,value;} rt_pair;
typedef struct {rt_pair *a; unsigned char *ctrl; size_t n,cap; uint64_t version;} rt_dict;
static rt_dict rt_dictionary(int site){return (rt_dict){0};}
static void rt_close_dict(rt_dict *d){free(d->a);}
static inline uint64_t rt_mix(int64_t key){
    uint64_t h=(uint64_t)key*UINT64_C(11400714819323198485);
    h^=h>>32;
    h*=UINT64_C(0xd6e8feb86659fd93);
    return h^(h>>31);
}
static inline unsigned rt_group(const unsigned char *p,unsigned char tag){
#ifdef __SSE2__
    __m128i group=_mm_loadu_si128((const __m128i*)p);
    return (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(group,_mm_set1_epi8((char)tag)));
#else
    unsigned m=0;
    for(unsigned j=0;j<16;j++)m|=(unsigned)(p[j]==tag)<<j;
    return m;
#endif
}
static inline size_t rt_probe(const rt_dict *d,int64_t key,uint64_t h){
    // Short scalar probes cost less than decoding a group on L1-resident maps.
    if(d->cap<=1024){
        size_t i=(((uint64_t)key)^((uint64_t)key>>16))&(d->cap-1);
        while(d->ctrl[i] && d->a[i].key!=key)i=(i+1)&(d->cap-1);
        return i;
    }
    unsigned char tag=(unsigned char)((h>>57)|128);
    size_t i=(h&(d->cap-1))&~(size_t)15;
    for(;;){
        unsigned mask=rt_group(d->ctrl+i,tag);
        while(mask){
            size_t j=i+__builtin_ctz(mask);
            if(d->a[j].key==key)return j;
            mask&=mask-1;
        }
        unsigned empty=rt_group(d->ctrl+i,0);
        if(empty)return i+__builtin_ctz(empty);
        i=(i+16)&(d->cap-1);
    }
}
static void rt_resize(rt_dict *d,size_t cap,int site){
    if(cap>PTRDIFF_MAX/(sizeof(rt_pair)+1))rt_fail(site,"Dictionary too large.");
    rt_dict old=*d;
    d->a=rt_alloc(cap,sizeof(rt_pair)+1,site,true);
    d->ctrl=(unsigned char*)(d->a+cap);
    d->cap=cap;
    for(size_t i=0;i<old.cap;i++)if(old.ctrl[i]){
        uint64_t h=rt_mix(old.a[i].key);
        size_t j=rt_probe(d,old.a[i].key,h);
        d->a[j]=old.a[i];
        d->ctrl[j]=old.ctrl[i];
    }
    free(old.a);
}
static void rt_put(rt_dict *d,int64_t key,int64_t value,int site){
    if(!d->cap)rt_resize(d,16,site);
    uint64_t h=rt_mix(key);
    size_t i=rt_probe(d,key,h);
    if(!d->ctrl[i]){
        if(d->n>=d->cap-d->cap/8){
            rt_resize(d,d->cap*2,site);
            i=rt_probe(d,key,h);
        }
        ++d->n;
        d->ctrl[i]=(unsigned char)((h>>57)|128);
    }
    d->a[i]=(rt_pair){key,value};
    rt_bump(&d->version,site);
}
static inline rt_pair *rt_get(rt_dict *d,int64_t key){
    if(!d->cap)return NULL;
    size_t i=rt_probe(d,key,rt_mix(key));
    return d->ctrl[i]?d->a+i:NULL;
}
static int64_t rt_lookup(rt_dict *d,int64_t key,int64_t fallback,int site){
    rt_pair *p=rt_get(d,key);
    return p?p->value:fallback;
}
static bool rt_has_key(rt_dict *d,int64_t key,int site){return rt_get(d,key)!=NULL;}
static rt_ref rt_entry_view(rt_dict *d,int64_t key,int site){
    rt_pair *p=rt_get(d,key);
    if(!p)rt_fail(site,"Missing key. Check has_key first.");
    return (rt_ref){&d->version,d->version,p->value};
}
typedef rt_dict rt_set;
static rt_set rt_set_new(int site){return rt_dictionary(site);}
static void rt_close_set(rt_set *s){rt_close_dict(s);}
static void rt_include(rt_set *s,int64_t x,int site){rt_put(s,x,1,site);}
static bool rt_member_of(rt_set *s,int64_t x,int site){return rt_has_key(s,x,site);}
static int64_t rt_cardinality(rt_set *s,int site){return (int64_t)s->n;}
static int64_t rt_key_count(rt_dict *d,int site){return (int64_t)d->n;}
static void rt_reserve_keys(rt_dict *d,int64_t n,int site){
    if(n<0 || n>PTRDIFF_MAX/17)rt_fail(site,"Invalid dictionary capacity.");
    size_t cap=16;
    while(cap-cap/8<(size_t)n)cap*=2;
    if(cap>d->cap)rt_resize(d,cap,site);
}
static void rt_reserve(rt_list *l,int64_t n,int site){
    if(n<0 || n>PTRDIFF_MAX/8)rt_fail(site,"Invalid list capacity.");
    if(n<=l->cap)return;
    void *p=realloc(l->a,(size_t)n*8);
    if(!p)rt_fail(site,"Cannot reserve list capacity.");
    rt_bump(&l->version,site);
    l->cap=n;l->a=p;
}
static int rt_compare(const void *a,const void *b){
    int64_t x=*(const int64_t*)a,y=*(const int64_t*)b;
    return (x>y)-(x<y);
}
static void rt_sort(rt_list *l,int site){
    if(l->n>1 && !l->sorted)qsort(l->a,l->n,8,rt_compare);
    l->sorted=true;
    rt_bump(&l->version,site);
}
static int64_t rt_lower_bound(rt_list *l,int64_t x,int site){
    if(!l->sorted && l->n>1)rt_fail(site,"Call sort before lower_bound.");
    int64_t lo=0,hi=l->n;
    while(lo<hi){
        int64_t mid=lo+(hi-lo)/2;
        if(l->a[mid]<x)lo=mid+1;else hi=mid;
    }
    return lo;
}
static rt_parsed rt_get_item(rt_list *l,int64_t i,int site){
    if(i<0||i>=l->n)return (rt_parsed){0};
    return (rt_parsed){true,l->a[i]};
}
static rt_parsed rt_get_key(rt_dict *d,int64_t key,int site){
    rt_pair *p=rt_get(d,key);
    return p?(rt_parsed){true,p->value}:(rt_parsed){0};
}
static rt_parsed rt_utf8_length(rt_text s,int site){
    int64_t n=0;
    for(int64_t i=0;i<s.size;n++){
        unsigned x=s.data[i++];
        if(x<128)continue;
        if(x<194||x>244)return (rt_parsed){0};
        unsigned k=x<224?1:x<240?2:3;
        if(s.size-i<k)return (rt_parsed){0};
        unsigned y=s.data[i];
        if((x==224&&y<160)||(x==237&&y>=160)||(x==240&&y<144)||(x==244&&y>=144))
            return (rt_parsed){0};
        while(k--)if((s.data[i++]&192)!=128)return (rt_parsed){0};
    }
    return (rt_parsed){true,n};
}
static double rt_sin(double x,int site){return sin(x);}
static double rt_cos(double x,int site){return cos(x);}
static double rt_hypot(double x,double y,int site){return hypot(x,y);}


// A directory owns its cursor and a reusable name view, just like a reader.
#ifndef _WIN32
#include <dirent.h>
#endif
typedef struct {
    rt_reader row;
    bool done;
#ifdef _WIN32
    HANDLE handle;
    WIN32_FIND_DATAW item;
    bool pending;
    unsigned char utf8[4*MAX_PATH+1];
#else
    DIR *handle;
#endif
} rt_dir;
static rt_dir rt_open_dir(rt_text s,int site){
    rt_dir d={0};
    d.row.error=true;
    if(s.size<=0 || s.size>=PTRDIFF_MAX || memchr(s.data,0,s.size))return d;
#ifdef _WIN32
    if(s.size>INT_MAX-4 || memchr(s.data,'*',s.size) || memchr(s.data,'?',s.size))return d;
    int n=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,(const char*)s.data,(int)s.size,NULL,0);
    if(!n || n>32764)return d;
    wchar_t *p=malloc(((size_t)n+3)*sizeof *p);
    if(!p)return d;
    if(!MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,(const char*)s.data,(int)s.size,p,n)){
        free(p);return d;
    }
    if(p[n-1]!=L'/' && p[n-1]!=L'\\')p[n++]=L'\\';
    p[n++]=L'*';p[n]=0;
    d.handle=FindFirstFileW(p,&d.item);
    DWORD err=GetLastError();
    free(p);
    if(d.handle==INVALID_HANDLE_VALUE){
        d.handle=NULL;
        if(err!=ERROR_FILE_NOT_FOUND)return d;
        d.done=true;
    }else d.pending=true;
#else
    char *p=malloc((size_t)s.size+1);
    if(!p)return d;
    memcpy(p,s.data,s.size);p[s.size]=0;
    d.handle=opendir(p);
    free(p);
    if(!d.handle)return d;
#endif
    d.row.error=false;
    return d;
}
static void rt_close_dir(rt_dir *d){
#ifdef _WIN32
    if(d->handle)FindClose(d->handle);
#else
    if(d->handle)closedir(d->handle);
#endif
}
static bool rt_dir_failed(rt_dir *d,int site){return d->row.error;}
static rt_view rt_entry_name(rt_dir *d,int site){return rt_line(&d->row,site);}
static bool rt_next_entry(rt_dir *d,int site){
    d->row.current=false;
    if(d->done||d->row.error)return false;
    rt_bump(&d->row.version,site);
    for(;;){
#ifdef _WIN32
        if(!d->pending && !FindNextFileW(d->handle,&d->item)){
            d->row.error=GetLastError()!=ERROR_NO_MORE_FILES;
            d->done=true;return false;
        }
        d->pending=false;
        int n=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,d->item.cFileName,-1,(char*)d->utf8,sizeof d->utf8,NULL,NULL);
        if(!n){d->row.error=true;return false;}
        unsigned char *name=d->utf8;
#else
        errno=0;
        struct dirent *entry=readdir(d->handle);
        if(!entry){d->row.error=errno!=0;d->done=true;return false;}
        unsigned char *name=(unsigned char*)entry->d_name;
#endif
        if(!strcmp((char*)name,".")||!strcmp((char*)name,".."))continue;
        d->row.borrowed=name;
        d->row.used=strlen((char*)name);
        d->row.current=true;
        return true;
    }
}


static rt_list rt_move(rt_list *l,int site){
    rt_list dest=*l;
    rt_bump(&l->version,site);
    uint64_t version=l->version;
    *l=(rt_list){.version=version};
    dest.version=0;
    return dest;
}
static void rt_extend(rt_list *l,rt_list *src,int site){
    if(!src->n)return;
    int64_t n=rt_add(l->n,src->n,site);
    if(n>l->cap){
        int64_t capacity=l->cap<=PTRDIFF_MAX/16?l->cap*2:n;
        rt_reserve(l,n>capacity?n:capacity,site);
    }
    rt_bump(&l->version,site);
    memcpy(l->a+l->n,src->a,(size_t)src->n*sizeof(int64_t));
    l->n=n;l->sorted=l->cached=false;
}
static rt_parsed rt_pop(rt_list *l,int site){
    if(!l->n)return (rt_parsed){0};
    rt_bump(&l->version,site);
    l->cached=false;
    return (rt_parsed){true,l->a[--l->n]};
}
