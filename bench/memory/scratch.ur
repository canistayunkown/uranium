// Repeated variable-size zeroed work buffers. Arguments are length, growth step and seed.
fn main(){
    let n=arg(0,1024)
    let delta=arg(1,0)
    let seed=arg(2,23)
    var sum=0
    let start=seconds()
    for i in 0..2048 {
        let width=n+(i%4)*delta
        var bins=array int(width)
        for j in 0..32 {
            let k=(i*37+j*73+seed)%width
            bins[k]+=j+1
            sum+=bins[(k+seed)%width]+bins[k]
        }
        sum+=bins[(i+seed)%width]
    }
    let stop=seconds()
    print(stop-start)
    print(sum)
}
