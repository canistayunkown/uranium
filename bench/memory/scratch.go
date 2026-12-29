package main
import ("os";"strconv";"time";"fmt")
func main(){
    n,_:=strconv.Atoi(os.Args[1]); d,_:=strconv.Atoi(os.Args[2]); seed,_:=strconv.Atoi(os.Args[3])
    sum:=0; t:=time.Now()
    var a []int
    for i:=0;i<2048;i++{
        w:=n+(i%4)*d
        if len(os.Args)==4 || cap(a)<w {a=make([]int,w)} else {a=a[:w];clear(a)}
        for j:=0;j<32;j++{
            k:=(i*37+j*73+seed)%w
            a[k]+=j+1
            sum+=a[(k+seed)%w]+a[k]
        }
        sum+=a[(i+seed)%w]
    }
    fmt.Println(time.Since(t).Seconds());fmt.Println(sum)
}
