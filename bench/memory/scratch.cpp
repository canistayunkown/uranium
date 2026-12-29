#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <chrono>
#include <vector>
using I=long long;
int main(int argc,char**v){
    I n=atoll(v[1]),delta=atoll(v[2]),seed=atoll(v[3]),sum=0;
    bool reuse=argc>4;
    auto start=std::chrono::steady_clock::now();
    {
        std::vector<I> saved;
        for(I i=0;i<2048;i++){
            I w=n+(i%4)*delta;
            std::vector<I> local;
            auto& a=reuse?saved:local;
            a.assign(w,0);
            for(I j=0;j<32;j++){
                I k=(i*37+j*73+seed)%w;
                a[k]+=j+1;
                sum+=a[(k+seed)%w]+a[k];
            }
            sum+=a[(i+seed)%w];
        }
    }
    printf("%.12f\n%lld\n",std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count(),sum);
}
