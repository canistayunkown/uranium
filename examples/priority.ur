fn main(){
    var q = queue_new()
    enqueue(edit q, 6)
    prepend(edit q, 9)
    enqueue(edit q, 4)
    var order = heap_new()
    while queue_size(q) > 0 {
        let next = dequeue(edit q)
        offer(edit order, or_int(next,0))
    }
    var out = buffer_new()
    append_text(edit out,"Order")
    append_byte(edit out,58)
    let title = finish(edit out)
    print(title)
    for i in 0..3 {
        let x = poll(edit order)
        print(or_int(x,0))
    }
}
