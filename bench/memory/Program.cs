using System;
using System.Diagnostics;
using System.Globalization;
class Scratch {
    static void Main(string[] v){
        int n=int.Parse(v[0]),d=int.Parse(v[1]),seed=int.Parse(v[2]);
        long sum=0;
        var t=Stopwatch.StartNew();
        long[] a=null;
        for(int i=0;i<2048;i++){
            int w=n+(i%4)*d;
            if(v.Length==3 || a==null || a.Length<w)a=new long[w];
            else Array.Clear(a,0,w);
            for(int j=0;j<32;j++){
                int k=(i*37+j*73+seed)%w;
                a[k]+=j+1;
                sum+=a[(k+seed)%w]+a[k];
            }
            sum+=a[(i+seed)%w];
        }
        Console.WriteLine(t.Elapsed.TotalSeconds.ToString("R",CultureInfo.InvariantCulture));
        Console.WriteLine(sum);
    }
}
