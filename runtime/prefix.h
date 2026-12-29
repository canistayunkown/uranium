// Optional scratch is kept off the stack. Failure leaves the scalar program intact.
static int64_t *rt_prefix_build(rt_text s,int64_t queries,int policy,uint64_t budget){
    if(s.size<4096 || queries<(policy==1?8:4))return NULL;
    if(policy==0 && queries<10){
        int same=0;
        for(int j=0;j<64;j++){
            int64_t i=((s.size-1)/64)*j;
            same+=s.data[i]==s.data[i+1];
        }
        if(same>32)return NULL;
    }
    size_t bytes=(257+4*256)*sizeof(int64_t);
    if(bytes>budget)return NULL;
    int64_t *out=calloc(1,bytes);
    if(!out)return NULL;
    int64_t *bins=out+257;
    int64_t i=0;
    for(;i<=s.size-4;i+=4){
        ++bins[s.data[i]];
        ++bins[256+s.data[i+1]];
        ++bins[512+s.data[i+2]];
        ++bins[768+s.data[i+3]];
    }
    for(;i<s.size;i++)++bins[s.data[i]];
    for(int j=0;j<256;j++)
        out[j+1]=out[j]+bins[j]+bins[256+j]+bins[512+j]+bins[768+j];
    return out;
}
