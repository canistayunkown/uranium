// Wider experimental histogram for dependent increments on repeated bytes.
static int64_t *rt_prefix_build(rt_text s,int64_t queries,int policy,uint64_t budget){
    const size_t bytes=(257+8*256)*sizeof(int64_t);
    if(s.size<4096 || queries<4 || bytes>budget)return NULL;
    int64_t *out=calloc(1,bytes);
    if(!out)return NULL;
    int64_t *bins=out+257;
    int64_t i=0;
    for(;i<=s.size-8;i+=8){
        for(int j=0;j<8;j++)++bins[j*256+s.data[i+j]];
    }
    for(;i<s.size;i++)++bins[s.data[i]];
    for(int k=0;k<256;k++){
        int64_t n=out[k];
        for(int j=0;j<8;j++)n+=bins[j*256+k];
        out[k+1]=n;
    }
    return out;
}
