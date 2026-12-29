fn main(){
    let args:Vec<_>=std::env::args().skip(1).map(|a|a.parse::<i64>().unwrap()).collect();
    let (n,delta,seed)=(args[0],args[1],args[2]);
    let mut sum=0i64;
    let start=std::time::Instant::now();
    let mut saved=Vec::<i64>::new();
    for i in 0..2048 {
        let w=n+(i%4)*delta;
        let mut local=Vec::new();
        let a=if args.len()>3{&mut saved}else{&mut local};
        a.clear();a.resize(w as usize,0);
        for j in 0..32{
            let k=(i*37+j*73+seed)%w;
            a[k as usize]+=j+1;
            sum+=a[((k+seed)%w) as usize]+a[k as usize];
        }
        sum+=a[((i+seed)%w) as usize];
    }
    drop(saved);
    println!("{}\n{}",start.elapsed().as_secs_f64(),sum);
}
