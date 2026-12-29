public class Scratch {
    public static void main(String[] v){
        int n=Integer.parseInt(v[0]),d=Integer.parseInt(v[1]),seed=Integer.parseInt(v[2]);
        long sum=0,t=System.nanoTime();
        long[] a=null;
        for(int i=0;i<2048;i++){
            int w=n+(i%4)*d;
            if(v.length==3 || a==null || a.length<w)a=new long[w];
            else java.util.Arrays.fill(a,0,w,0L);
            for(int j=0;j<32;j++){
                int k=(i*37+j*73+seed)%w;
                a[k]+=j+1;
                sum+=a[(k+seed)%w]+a[k];
            }
            sum+=a[(i+seed)%w];
        }
        System.out.println((System.nanoTime()-t)/1e9);System.out.println(sum);
    }
}
