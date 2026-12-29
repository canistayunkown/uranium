"""Named kernels in Uranium plus separate Python answer functions."""
from collections import Counter
from itertools import groupby,accumulate
import math,re,bisect,statistics
cases=[]
def add(name,code,oracle):
    cases.append((group,name,code,oracle))
def scan(name,body,oracle,initial='',start='0',end='n',tail=''):
    add(name,f'{initial}\nfor i in {start}..{end} {{ let x = a[i]; {body} }}\n{tail}',oracle)
def count(name,cond,pred):
    scan(name,'if '+cond+' { z+=1 }',lambda a:sum(map(pred,a)))
def pairs(a):return zip(a,a[1:])
def runs(a):return [len(list(g)) for _,g in groupby(a)]
def h(a):return Counter(a)

group='Arithmetic'
scan('sum','z+=x',sum)
scan('product residue','z=(z*(x+1))%1000003',lambda a:math.prod(x+1 for x in a)%1000003,'z=1')
scan('Euclidean adjacent gcd','var u=x;var v=a[i-1];while v>0 {let r=u%v;u=v;v=r};z+=u',lambda a:sum(math.gcd(x,y) for x,y in pairs(a)),start='1')
scan('decimal digit mass','var y=x;while y>0 { z+=y%10;y=y/10 }',lambda a:sum(int(c) for x in a for c in str(x)))
scan('alternating checksum','if i%2==0 {z+=x} else {z-=x}',lambda a:sum(a[::2])-sum(a[1::2]))
scan('integer square roots','var r=0;while (r+1)*(r+1)<=x {r+=1};z+=r',lambda a:sum(map(math.isqrt,a)))
scan('prime membership','var d=2;var ok=1;while d*d<=x {if x%d==0 {ok=0};d+=1};if x>=2 {z+=ok}',lambda a:sum(x>=2 and all(x%d for d in range(2,math.isqrt(x)+1)) for x in a))
scan('factor of two valuation','var y=x;while y>0 and y%2==0 {y=y/2;z+=1}',lambda a:sum((x&-x).bit_length()-1 for x in a if x))
group='Statistics'
scan('energy','z+=x*x',lambda a:sum(x*x for x in a))
scan('variance numerator','z+=x*x;s+=x',lambda a:len(a)*sum(x**2 for x in a)-sum(a)**2,'var s=0',tail='z=z*n-s*s')
scan('range','if x<lo {lo=x};if x>hi {hi=x}',lambda a:max(a)-min(a),'var lo=256;var hi=0',tail='z=hi-lo')
scan('centered absolute deviation','if x>127 {z+=x-127} else {z+=127-x}',lambda a:sum(abs(x-127) for x in a))
scan('linear trend moment','z+=x*(2*i-n+1)',lambda a:2*sum(i*x for i,x in enumerate(a))-(len(a)-1)*sum(a))
scan('maximum drawdown','if x>peak {peak=x};if peak-x>z {z=peak-x}',lambda a:max(p-x for p,x in zip(accumulate(a,max),a)),'var peak=0')
group='Search'
scan('first zero','if x==0 and z==n {z=i}',lambda a:(a+b'\0').index(0),'z=n')
scan('last delimiter','if x==58 {z=i}',lambda a:a.rfind(b':'),'z=0-1')
scan('argmax','if x>a[z] {z=i}',lambda a:a.index(max(a)))
scan('byte pair hits','if x==97 and a[i+1]==98 {z+=1}',lambda a:a.count(b'ab'),end='n-1')
scan('palindrome mismatches','if x!=a[n-i-1] {z+=1}',lambda a:sum(x!=y for x,y in zip(a,a[::-1]))//2,end='n/2')
scan('longest nonzero span','if x==0 {t=0} else {t+=1};if t>z {z=t}',lambda a:max(map(len,a.split(b'\0'))),'var t=0')
group='Text'
count('ASCII digit classification','x>=48 and x<=57',lambda x:48<=x<=57)
count('control characters','x<32 or x==127',lambda x:x<32 or x==127)
scan('ASCII lowercase sum','if x>=65 and x<=90 {z+=x+32} else {z+=x}',lambda a:sum(a.lower()))
scan('whitespace tokenization','if x==32 or x==10 or x==9 {inside=0} else {if inside==0 {z+=1};inside=1}',lambda a:len(re.findall(rb'[^ \t\n]+',a)),'var inside=0')
scan('line width maximum','if x==10 {t=0} else {t+=1};if t>z {z=t}',lambda a:max(map(len,a.split(b'\n'))),'var t=0')
scan('quote-aware comma count','if x==34 {q=1-q};if x==44 and q==0 {z+=1}',lambda a:sum(s.count(b',') for s in a.split(b'"')[::2]),'var q=0')
scan('tab stop expansion','if x==9 {z+=8-z%8} else {z+=1}',lambda a:len(a.replace(b'\n',b'A').replace(b'\r',b'A').expandtabs()))
count('UTF8 leading bytes','x<128 or x>=192',lambda x:x&192!=128)
group='Parsing'
scan('decimal field sum','if x>=48 and x<=57 {t=(10*t+x-48)%100000} else {z+=t;t=0}',lambda a:sum(int(s[-5:]) for s in re.findall(rb'\d+',a)),'var t=0',tail='z+=t')
scan('hex nibble sum','if x>=48 and x<=57 {z+=x-48};if x>=65 and x<=70 {z+=x-55};if x>=97 and x<=102 {z+=x-87}',lambda a:sum(int(chr(x),16) for x in a if x in b'0123456789abcdefABCDEF'))
scan('big endian words','if i%2==1 {z+=a[i-1]*256+x}',lambda a:sum(int.from_bytes(a[i:i+2],'big') for i in range(0,len(a)-1,2)))
scan('balanced prefix depth','if x==40 {d+=1};if x==41 {d-=1};if d>z {z=d}',lambda a:max([0,*accumulate((x==40)-(x==41) for x in a)]),'var d=0')
scan('length prefixed records','if i==next {if i+x<n {z+=1};next=i+x+1}',lambda a:records(a),'var next=0')
def records(a):
    i=0;c=0
    while i<len(a):
        i+=1+a[i];c+=i<=len(a)
    return c
group='Compression'
scan('run length pairs','if i==0 or x!=a[i-1] {z+=2}',lambda a:2*len(runs(a)))
scan('longest equal run','if i>0 and x==a[i-1] {t+=1} else {t=1};if t>z {z=t}',lambda a:max(runs(a)),'var t=0')
scan('base128 size','z+=1+x/128',lambda a:sum(max(1,(x.bit_length()+6)//7) for x in a))
scan('delta escape cost','let delta=x-a[i-1];if delta>=0-7 and delta<=7 {z+=1} else {z+=3}',lambda a:sum(1 if abs(x-y)<=7 else 3 for x,y in pairs(a)),start='1')
scan('zero suppression bitmap','if x!=0 {z+=1}',lambda a:(len(a)+7)//8+len(a)-a.count(0),'z=(n+7)/8')
group='Collections'
hist='var bins=array int(256);for i in 0..n {bins[a[i]]+=1};'
def bins(name,body,oracle,init=''):
    add(name,hist+init+';for j in 0..256 {let c=bins[j];'+body+'}',oracle)
bins('distinct keys','if c>0 {z+=1}',lambda a:len(set(a)))
bins('singleton keys','if c==1 {z+=1}',lambda a:list(h(a).values()).count(1))
bins('mode with low tie','if c>bins[z] {z=j}',lambda a:min(k for k,v in h(a).items() if v==max(h(a).values())))
bins('equal key pairs','z+=c*(c-1)/2',lambda a:sum(math.comb(v,2) for v in h(a).values()))
bins('weighted rank upper median','s+=c;if s>n/2 and z==256 {z=j}',lambda a:statistics.median_high(a),'var s=0;z=256')
bins('complement join','if j<128 {z+=c*bins[255-j]}',lambda a:sum(h(a)[255-k]*v for k,v in h(a).items() if k<128))
scan('first occurrences checksum','if seen[x]==0 {z+=i;seen[x]=1}',lambda a:sum(a.index(x) for x in set(a)),'var seen=array int(256)')
scan('last reuse distance','if seen[x]>0 {z+=i+1-seen[x]};seen[x]=i+1',lambda a:sum(a.rindex(x)-a.index(x) for x in set(a)),'var seen=array int(256)')
group='Sorting'
def sortcase(name,body):
    add(name,'var v=array int(128);for i in 0..128 {v[i]=a[i]};'+body+';for i in 0..128 {z+=v[i]*(i+1)}',lambda a:sum((i+1)*x for i,x in enumerate(sorted(a[:128]))))
sortcase('insertion sort','for i in 1..128 {let x=v[i];var j=i;while j>0 and v[j-1]>x {v[j]=v[j-1];j-=1};v[j]=x}')
sortcase('selection sort','for i in 0..128 {var k=i;for j in i+1..128 {if v[j]<v[k] {k=j}};let t=v[k];v[k]=v[i];v[i]=t}')
sortcase('bubble sort','for i in 0..128 {for j in 1..128-i {if v[j-1]>v[j] {let t=v[j];v[j]=v[j-1];v[j-1]=t}}}')
sortcase('shell sort','var gap=64;while gap>0 {for i in gap..128 {let x=v[i];var j=i;while j>=gap and v[j-gap]>x {v[j]=v[j-gap];j-=gap};v[j]=x};gap=gap/2}')
sortcase('counting sort','var c=array int(256);for i in 0..128 {c[v[i]]+=1};var k=0;for j in 0..256 {for i in 0..c[j] {v[k]=j;k+=1}}')
group='Signals'
scan('lag-one correlation','z+=x*a[i-1]',lambda a:sum(x*y for x,y in pairs(a)),start='1')
scan('crossing count','if (x<128)!=(a[i-1]<128) {z+=1}',lambda a:sum((x<128)!=(y<128) for x,y in pairs(a)),start='1')
scan('total variation','let d=x-a[i-1];if d>0 {z+=d} else {z-=d}',lambda a:sum(abs(y-x) for x,y in pairs(a)),start='1')
scan('local maxima','if x>a[i-1] and x>a[i+1] {z+=1}',lambda a:sum(u<v>w for u,v,w in zip(a,a[1:],a[2:])),start='1',end='n-1')
scan('rolling box filter','s+=x;if i>=8 {s-=a[i-8]};if i>=7 {z+=s/8}',lambda a:sum(sum(a[i-7:i+1])//8 for i in range(7,len(a))),'var s=0')
scan('second difference power','let y=a[i-1]-2*x+a[i+1];z+=y*y',lambda a:sum((x-2*y+z)**2 for x,y,z in zip(a,a[1:],a[2:])),start='1',end='n-1')


group='Matrix'
add('trace','for i in 0..32 {z+=a[i*33]}',lambda a:sum(a[:1024:33]))
add('matrix product diagonal','for i in 0..32 {for j in 0..32 {z+=a[i*32+j]*a[1024+j*32+i]}}',lambda a:sum(a[i]*a[1024+(i%32)*32+i//32] for i in range(1024)))
add('transpose','var m=array int(1024);for i in 0..32 {for j in 0..32 {m[i*32+j]=a[j*32+i]}};for i in 0..1024 {z+=m[i]*(i+1)}',lambda a:sum((i%32*32+i//32+1)*x for i,x in enumerate(a[:1024])))
add('matrix vector multiply','for i in 0..32 {var r=0;for j in 0..32 {r+=a[i*32+j]*a[1024+j]};z+=r*r}',lambda a:sum(sum(x*y for x,y in zip(a[i:i+32],a[1024:1056]))**2 for i in range(0,1024,32)))
add('triangular row sum maximum','for i in 0..32 {var r=0;for j in 0..i+1 {r+=a[i*32+j]};if r>z {z=r}}',lambda a:max(sum(a[i*32:i*32+i+1]) for i in range(32)))
add('matrix multiply','for i in 0..16 {for j in 0..16 {var r=0;for k in 0..16 {r+=a[i*16+k]*a[256+k*16+j]};z+=r*(i*16+j+1)}}',lambda a:sum((i*16+j+1)*sum(x*y for x,y in zip(a[i*16:i*16+16],a[256+j:512:16])) for i in range(16) for j in range(16)))
group='Imaging'
def image(name,code,f):
    add(name,'for y in 1..63 {for x in 1..63 {let k=y*64+x;let c=a[k];let l=a[k-1];let r=a[k+1];let u=a[k-64];let b=a[k+64];'+code+'}}',
        lambda a:sum(f(a[k],a[k-1],a[k+1],a[k-64],a[k+64]) for k in range(65,4031) if 0<k%64<63))
image('laplacian energy','let d=l+r+u+b-4*c;z+=d*d',lambda c,l,r,u,b:(l+r+u+b-4*c)**2)
image('cross blur','z+=(4*c+l+r+u+b)/8',lambda c,l,r,u,b:(4*c+l+r+u+b)//8)
image('gradient magnitude squared','z+=(r-l)*(r-l)+(b-u)*(b-u)',lambda c,l,r,u,b:(r-l)**2+(b-u)**2)
image('binary erosion','if c>=128 and l>=128 and r>=128 and u>=128 and b>=128 {z+=1}',lambda *v:min(v)>=128)
image('contrast clipping','let t=5*c-l-r-u-b;if t>255 {z+=255} else {if t>0 {z+=t}}',lambda c,l,r,u,b:min(255,max(0,5*c-l-r-u-b)))
scan('RGB luminance','if i%3==0 {z+=(77*x+150*a[i+1]+29*a[i+2])/256}',lambda a:sum((77*r+150*g+29*b)//256 for r,g,b in zip(a[::3],a[1::3],a[2::3])),end='n-2')
group='Graph'
def edges(a):return list(zip((x%64 for x in a[:1024:2]),(x%64 for x in a[1:1024:2])))
adj='var g=array int(4096);for i in 0..512 {let u=a[i*2]%64;let v=a[i*2+1]%64;g[u*64+v]=1};'
add('distinct directed edges',adj+'for i in 0..4096 {z+=g[i]}',lambda a:len(set(edges(a))))
add('reciprocal edges',adj+'for i in 0..64 {for j in 0..i {z+=g[i*64+j]*g[j*64+i]}}',lambda a:sum(i<j and (j,i) in set(edges(a)) for i,j in set(edges(a))))
add('directed triangles',adj+'for i in 0..64 {for j in 0..64 {if g[i*64+j]>0 {for k in 0..64 {z+=g[j*64+k]*g[k*64+i]}}}}',lambda a:tri(a))
def tri(a):
    e=set(edges(a))
    return sum((j,k) in e and (k,i) in e for i,j in e for k in range(64))
add('max outdegree','var d=array int(64);for i in 0..512 {let k=a[i*2]%64;d[k]+=1;if d[k]>z {z=d[k]}}',lambda a:max(Counter(x for x,y in edges(a)).values()))
add('BFS distances',adj+'var q=array int(64);var d=array int(64);d[0]=1;var head=0;var tail=1;while head<tail {let u=q[head];head+=1;for j in 0..64 {if g[u*64+j]>0 and d[j]==0 {d[j]=d[u]+1;z+=d[u];q[tail]=j;tail+=1}}}',lambda a:bfs(a))
def bfs(a):
    left=set(range(1,64));cur={0};s=0;k=1
    while cur:
        cur={y for x,y in edges(a) if x in cur}&left
        left-=cur;s+=k*len(cur);k+=1
    return s
group='Dynamic programming'
scan('maximum subarray','s+=x-128;if s<0 {s=0};if s>z {z=s}',lambda a:kadane(a),'var s=0')
def kadane(a):
    lo=0;best=0
    for x in accumulate(v-128 for v in a):
        lo=min(x,lo);best=max(best,x-lo)
    return best
scan('nonadjacent maximum','let t=z;if prev+x>z {z=prev+x};prev=t',lambda a:independent(a),'var prev=0')
def independent(a):
    take=skip=0
    for x in a:take,skip=skip+x,max(take,skip)
    return max(take,skip)
add('longest increasing subsequence','var d=array int(256);for i in 0..256 {d[i]=1;for j in 0..i {if a[j]<a[i] and d[j]>=d[i] {d[i]=d[j]+1}};if d[i]>z {z=d[i]}}',lambda a:lis(a))
def lis(a):
    b=[]
    for x in a[:256]:
        i=bisect.bisect_left(b,x);b[i:i+1]=[x]
    return len(b)
add('0-1 knapsack','var d=array int(257);for i in 0..128 {let w=a[i]+1;for j in 0..257-w {let v=d[256-j-w]+a[128+i];if v>d[256-j] {d[256-j]=v}}};z=d[256]',lambda a:knapsack(a))
def knapsack(a):
    d={0:0}
    for x,y in zip(a[:128],a[128:256]):
        for w,v in list(d.items()):
            k=w+x+1
            if k<=256:d[k]=max(v+y,d.get(k,0))
    return max(d.values())
add('minimum grid path','var d=array int(32);for i in 0..32 {for j in 0..32 {if j>0 and (i==0 or d[j-1]<d[j]) {d[j]=d[j-1]};d[j]+=a[i*32+j]}};z=d[31]',lambda a:path(a))
def path(a):
    d={-32:0}
    for i,x in enumerate(a[:1024]):d[i]=x+min(d.get(i-32,10**9),d[i-1] if i%32 else 10**9)
    return d[1023]
group='Systems'
scan('population count','var v=x;while v>0 {z+=v%2;v=v/2}',lambda a:sum(map(int.bit_count,a)))
scan('byte reversal','var v=x;var y=0;for j in 0..8 {y=y*2+v%2;v=v/2};z+=y',lambda a:sum(int(f'{x:08b}'[::-1],2) for x in a))
scan('page transitions','if x/16!=a[i-1]/16 {z+=1}',lambda a:sum(x//16!=y//16 for x,y in pairs(a)),start='1')
scan('direct mapped cache misses','let k=x%16;if slots[k]!=x+1 {z+=1;slots[k]=x+1}',lambda a:misses(a),'var slots=array int(16)')
def misses(a):
    return sum(len(runs([x for x in a if x%16==k])) for k in range(16))
scan('alignment padding','z+=(8-x%8)%8',lambda a:sum((-x)%8 for x in a))
scan('base 256 carry','let t=x+a[n-1-i]+carry;carry=t/256;z+=t%256',lambda a:sum((int.from_bytes(a,'little')+int.from_bytes(a,'big')).to_bytes(len(a)+1,'little')[:-1]),'var carry=0')
group='Physics'
scan('velocity integration','v+=x-128;z+=v',lambda a:sum((len(a)-i)*(x-128) for i,x in enumerate(a)),'var v=0')
scan('wall collision count','p+=x-128;if p<0 {p=0-p;z+=1};if p>255 {p=510-p;z+=1}',lambda a:collide(a),'var p=128')
def collide(a):
    p=128;hits=0
    for x in a:
        p+=x-128;hits+=not 0<=p<=255;p=255-abs(p%510-255)
    return hits
scan('circle intersection','if i%4==0 {let u=x-a[i+2];let v=a[i+1]-a[i+3];if u*u+v*v<=4096 {z+=1}}',lambda a:sum(math.hypot(x-u,y-v)<=64 for x,y,u,v in zip(a[::4],a[1::4],a[2::4],a[3::4])),end='n-3')
scan('Manhattan route','let d=x-a[i-2];if d<0 {z-=d} else {z+=d}',lambda a:sum(abs(u-v) for u,v in zip(a,a[2:])),start='2')
scan('pair potential','if i%2==0 {let d=x-a[i+1];z+=100000/(1+d*d)}',lambda a:sum(100000//(1+(x-y)**2) for x,y in zip(a[::2],a[1::2])),end='n-1')
group='Relational'
scan('group by sum peak','if i%2==0 {s[x]+=a[i+1];if s[x]>z {z=s[x]}}',lambda a:max(sum(y for x,y in zip(a[::2],a[1::2]) if x==k) for k in set(a[::2])),'var s=array int(256)',end='n-1')
scan('semi join','if x<64 {seen[x]=1} else {if seen[x%64]>0 {z+=1}}',lambda a:sum(x>=64 and x%64 in a[:i] for i,x in enumerate(a)),'var seen=array int(64)')
scan('running distinct pairs','let key=x*256+a[i-1];if seen[key]==0 {z+=1;seen[key]=1}',lambda a:len(set(pairs(a))),'var seen=array int(65536)',start='1')
scan('range filtered revenue','if i%2==0 and x>=64 and x<192 {z+=a[i+1]}',lambda a:sum(y for x,y in zip(a[::2],a[1::2]) if 64<=x<192),end='n-1')
scan('per key record highs','if i%2==0 and a[i+1]>best[x] {best[x]=a[i+1];z+=1}',lambda a:highs(a),'var best=array int(256)',end='n-1')
def highs(a):
    seen=Counter();c=0
    for x,y in zip(a[::2],a[1::2]):
        c+=y>seen[x];seen[x]=max(seen[x],y)
    return c
group='Numerical'
scan('polynomial evaluation','z+=((x*3+5)*x+7)*x+11',lambda a:sum(3*x**3+5*x**2+7*x+11 for x in a))
scan('trapezoid area doubled','z+=a[i-1]+x',lambda a:sum(a)*2-a[0]-a[-1],start='1')
scan('Simpson weighted integral','if i==0 or i==n-1 {z+=x} else {z+=x*(2+2*(i%2))}',lambda a:a[0]+a[-1]+4*sum(a[1:-1:2])+2*sum(a[2:-1:2]))
scan('modular powers','var v=x;var y=1;var e=17;while e>0 {if e%2==1 {y=(y*v)%65521};v=(v*v)%65521;e=e/2};z+=y',lambda a:sum(pow(x,17,65521) for x in a))
scan('clamped linear interpolation','if x<50 {z+=10} else {if x>=150 {z+=90} else {z+=10+(x-50)*80/100}}',lambda a:sum(max(10,min(90,10+(x-50)*4//5)) for x in a))
assert len(cases)>=100 and len(set(x[1] for x in cases))==len(cases)
