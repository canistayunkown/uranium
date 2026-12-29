// Uranium 1.0.0-rc.1. Embedded in the generated C translation unit.
#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#endif
#include <ctype.h>
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/stat.h>
#ifndef _WIN32
#include <unistd.h>
#endif
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#ifdef __MINGW32__
int _dowildcard = 0; // Patterns and Unicode arguments must stay literal.
#endif
#endif

static int rt_argc;
static char **rt_argv;
static const char *rt_location(int site);
_Noreturn static void rt_fail(int line, const char *message) {
    fprintf(stderr, "Uranium runtime error %s\n%s\n", rt_location(line), message);
    exit(2);
}
#define RT_CHECKED(NAME, BUILTIN) \
static inline int64_t NAME(int64_t a, int64_t b, int line) { \
    int64_t result; \
    if (BUILTIN(a, b, &result)) rt_fail(line, "Integer overflow. Reduce the operands."); \
    return result; \
}
RT_CHECKED(rt_add, __builtin_add_overflow)
RT_CHECKED(rt_sub, __builtin_sub_overflow)
RT_CHECKED(rt_mul, __builtin_mul_overflow)
static inline void rt_divisor(int64_t a, int64_t b, int line) {
    if (b == 0) rt_fail(line, "Integer division by zero.");
    if (a == INT64_MIN && b == -1) rt_fail(line, "Integer division overflow.");
}
static inline int64_t rt_div(int64_t a, int64_t b, int line) {
    rt_divisor(a, b, line);
    return a / b;
}
static inline int64_t rt_mod(int64_t a, int64_t b, int line) {
    rt_divisor(a, b, line);
    return a % b;
}
static int64_t rt_arg(int64_t index, int64_t fallback, int line) {
    if (index < 0) rt_fail(line, "Argument indices start at zero.");
    if (index >= rt_argc - 1) return fallback;
    char *end;
    const char *s = rt_argv[index+1];
    errno = 0;
    intmax_t v = strtoimax(s, &end, 10);
    if (errno || end == s || *end || v < INT64_MIN || v > INT64_MAX)
        rt_fail(line, "Expected an integer command-line argument.");
    return (int64_t)v;
}
static int64_t rt_read_int(int line) {
    char buf[128], *end;
    fflush(stdout);
    if (!fgets(buf, sizeof buf, stdin)) rt_fail(line, "Input ended. Enter one integer per line.");
    size_t n = 0;
    while (buf[n]) ++n;
    if (n == sizeof buf - 1 && buf[n - 1] != '\n') rt_fail(line, "Input line too long.");
    errno = 0;
    intmax_t value = strtoimax(buf, &end, 10);
    if (errno || end == buf || value < INT64_MIN || value > INT64_MAX)
        rt_fail(line, "Expected an integer.");
    while (isspace((unsigned char)*end)) ++end;
    if (*end) rt_fail(line, "Enter one integer per line.");
    return (int64_t)value;
}
static int64_t rt_count(int64_t n, int line, bool array) {
    if (n < 0) rt_fail(line, array ? "Negative array size." : "Negative batch size.");
    return n;
}
static void *rt_alloc(int64_t n, size_t bytes, int line, bool array) {
    if ((uint64_t)n > (uint64_t)PTRDIFF_MAX / bytes) rt_fail(line, array ? "Array too large." : "Batch too large.");
    void *buf = calloc(n ? (size_t)n : 1, bytes);
    if (!buf) rt_fail(line, "Out of memory. Reduce the requested length.");
    return buf;
}
static inline int64_t rt_index(int64_t ix, int64_t size, int line) {
    if (ix < 0 || ix >= size) rt_fail(line, "Storage index out of bounds. Use 0 <= index < len(storage).");
    return ix;
}
static inline int64_t rt_bucket(int64_t x, uint64_t mask, int site) {
    uint64_t low = (uint64_t)x & mask;
    if (x < 0 && low != 0)
        rt_fail(site, "Storage index out of bounds. Use 0 <= index < len(storage).");
    return (int64_t)low;
}
static double rt_seconds(void) {
#ifdef _WIN32
    LARGE_INTEGER freq, now;
    if (!QueryPerformanceFrequency(&freq) || !QueryPerformanceCounter(&now)) rt_fail(0, "Clock failed.");
    return (double)now.QuadPart / (double)freq.QuadPart;
#else
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) rt_fail(0, "Clock failed.");
    return (double)ts.tv_sec + ts.tv_nsec * 1e-9;
#endif
}

// Immutable byte spans. File buffers live for main, literals and argv for the
// entire process. Slices borrow storage and carry their length explicitly.
#include <string.h>
typedef struct {
    const unsigned char *data;
    int64_t size;
} rt_text;
#define RT_LITERAL(s) ((rt_text){(const unsigned char *)(s), (int64_t)(sizeof(s)-1)})

static inline bool rt_equal(rt_text a, rt_text b) {
    return a.size == b.size && (!a.size || memcmp(a.data,b.data,(size_t)a.size)==0);
}
static inline rt_text rt_slice(rt_text a, int64_t lo, int64_t hi, int site) {
    if (lo < 0 || hi < lo || hi > a.size)
        rt_fail(site, "Invalid slice. Use 0 <= start <= end <= len(text).");
    return (rt_text){a.data + lo, hi-lo};
}
#ifdef __SSE2__
#include <emmintrin.h>
#endif
#if defined(RT_SEARCH) && (defined(__x86_64__) || defined(__i386__)) && (defined(__GNUC__) || defined(__clang__))
#include <immintrin.h>
#define RT_X86_DISPATCH 1
__attribute__((target("avx2")))
static int64_t rt_find_wide(rt_text a,rt_text b,size_t left){
    const unsigned char *p=a.data;
    __m256i u=_mm256_set1_epi8((char)b.data[0]),v=_mm256_set1_epi8((char)b.data[b.size-1]);
    while(left>=32){
        __m256i x=_mm256_loadu_si256((const __m256i*)p);
        __m256i y=_mm256_loadu_si256((const __m256i*)(p+(b.size-1)));
        unsigned mask=(unsigned)_mm256_movemask_epi8(_mm256_and_si256(_mm256_cmpeq_epi8(u,x),_mm256_cmpeq_epi8(v,y)));
        while(mask){
            const unsigned char *q=p+__builtin_ctz(mask);
            if(b.size==2||!memcmp(q+1,b.data+1,(size_t)b.size-2))return q-a.data;
            mask&=mask-1;
        }
        p+=32;left-=32;
    }
    for(;left;--left,++p)if(*p==*b.data&&!memcmp(p,b.data,(size_t)b.size))return p-a.data;
    return -1;
}
#endif
static int64_t rt_find(rt_text a, rt_text b) {
    if (!b.size) return 0;
    if (b.size > a.size) return -1;
    const unsigned char *p=a.data;
    size_t left=(size_t)(a.size-b.size)+1;
#ifdef __SSE2__
#ifdef RT_X86_DISPATCH
    if(left>=512 && b.size>=2 && __builtin_cpu_supports("avx2"))return rt_find_wide(a,b,left);
#endif
    if(b.size>=2 && left>=64){
        __m128i first=_mm_set1_epi8((char)b.data[0]);
        __m128i last=_mm_set1_epi8((char)b.data[b.size-1]);
        while(left>=16){
            __m128i u=_mm_loadu_si128((const __m128i*)p);
            __m128i v=_mm_loadu_si128((const __m128i*)(p+(b.size-1)));
            unsigned m=_mm_movemask_epi8(_mm_and_si128(_mm_cmpeq_epi8(u,first),_mm_cmpeq_epi8(v,last)));
            while(m){
                const unsigned char *q=p+__builtin_ctz(m);
                if(b.size==2 || !memcmp(q+1,b.data+1,(size_t)b.size-2))return q-a.data;
                m&=m-1;
            }
            left-=16;p+=16;
        }
    }
#endif
    while (left) {
        const unsigned char *q=memchr(p,b.data[0],left);
        if (q==NULL) break;
        if (b.size==1 || memcmp(q,b.data,(size_t)b.size)==0)
            return (int64_t)(q-a.data);
        left-=(size_t)(q-p)+1;
        p=q+1;
    }
    return -1;
}
// Arguments are UTF-8 in Uranium. File contents stay raw.
#ifdef _WIN32
#include <shellapi.h>
#include <io.h>
#include <fcntl.h>
static char **rt_utf8;
static void rt_release_args(void) {
    if (rt_utf8) for (int j=0;j<rt_argc;j++) free(rt_utf8[j]);
    free(rt_utf8);
}
static const char *rt_argument(int i) {
    if (!rt_utf8) {
        int n=0;
        wchar_t **args=CommandLineToArgvW(GetCommandLineW(),&n);
        if (!args || n!=rt_argc) rt_fail(0,"Cannot decode arguments.");
        rt_utf8=calloc(n,sizeof *rt_utf8);
        if (!rt_utf8 || atexit(rt_release_args)) rt_fail(0,"Cannot store arguments.");
        for(int j=0;j<n;j++){
            int size=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,args[j],-1,NULL,0,NULL,NULL);
            if (!size || !(rt_utf8[j]=malloc(size)) ||
                !WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,args[j],-1,rt_utf8[j],size,NULL,NULL))
                rt_fail(0,"Invalid Unicode argument or out of memory.");
        }
        LocalFree(args);
    }
    return rt_utf8[i];
}
static FILE *rt_open_binary(const char *path) {
    int n=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,path,-1,NULL,0);
    if(!n) return NULL;
    wchar_t *wide=malloc(sizeof *wide*(size_t)n);
    if(!wide) return NULL;
    FILE *f=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,path,-1,wide,n)?_wfopen(wide,L"rb"):NULL;
    free(wide);
    return f;
}
#else
static const char *rt_argument(int i) {return rt_argv[i];}
static FILE *rt_open_binary(const char *path) {return fopen(path,"rb");}
#endif

static inline rt_text rt_arg_text(int64_t index, rt_text fallback, int site) {
    if (index<0) rt_fail(site,"Argument indices start at zero.");
    if (index>=rt_argc-1) return fallback;
    const char *s=rt_argument((int)index+1);
    return (rt_text){(const unsigned char *)s,(int64_t)strlen(s)};
}
static void rt_print_text(rt_text t) {
    if (t.size) fwrite(t.data,1,(size_t)t.size,stdout);
    putchar('\n');
}
static rt_text rt_read_file(rt_text filename, int site) {
    if (filename.size<=0 || (uint64_t)filename.size >= (uint64_t)PTRDIFF_MAX ||
        memchr(filename.data,0,(size_t)filename.size))
        rt_fail(site,"Use a nonempty file path without zero bytes.");
    char *path=malloc((size_t)filename.size+1);
    if (!path) rt_fail(site,"Out of memory for path.");
    memcpy(path,filename.data,(size_t)filename.size);
    path[filename.size]=0;
    FILE *f=rt_open_binary(path);
    free(path);
    if (!f) rt_fail(site,"Could not open file for reading. Check the path and permissions.");
    size_t cap=16384, used=0;
    // Reserve a sentinel byte for EOF detection, retaining growth for changing files and pipes.
#ifdef _WIN32
    struct _stat64 info;
    if(!_fstat64(_fileno(f),&info) && (info.st_mode&_S_IFMT)==_S_IFREG &&
#else
    struct stat info;
    if(!fstat(fileno(f),&info) && S_ISREG(info.st_mode) &&
#endif
       info.st_size>0 && info.st_size<PTRDIFF_MAX)cap=(size_t)info.st_size+1;
    unsigned char *buf=malloc(cap);
    if(!buf && cap>16384){cap=16384;buf=malloc(cap);}
    if (!buf) { fclose(f); rt_fail(site,"Out of memory for file."); }
    for (;;) {
        size_t got=fread(buf+used,1,cap-used,f);
        used+=got;
        if (ferror(f)) { free(buf); fclose(f); rt_fail(site,"File read failed."); }
        if (feof(f)) break;
        if (!got) { free(buf); fclose(f); rt_fail(site,"File stopped responding."); }
        if (cap==used) {
            if (cap > (size_t)PTRDIFF_MAX/2) {
                free(buf); fclose(f); rt_fail(site,"File too large for this host.");
            }
            cap*=2;
            unsigned char *bigger=realloc(buf,cap);
            if (!bigger) { free(buf); fclose(f); rt_fail(site,"File does not fit in memory."); }
            buf=bigger;
        }
    }
    if (fclose(f)!=0) { free(buf); rt_fail(site,"File close failed."); }
    return (rt_text){buf,(int64_t)used};
}
