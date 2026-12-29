fn main(){
    var data = list_new()
    for i in 0..4096 { push(edit data,4096-i) }
    var sorted = sorted_worker(edit data)
    print(size(data))
    print(item(sorted,0))
    print(item(sorted,4095))
}
