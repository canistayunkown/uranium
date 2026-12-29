fn main() {
    var g = graph_new()
    let a = node(edit g, 7)
    let b = node(edit g, 11)
    edge(edit g, a, 0, b)
    edge(edit g, b, 1, a)
    unpin(edit g, b)
    print(collect(edit g))
    print(payload(g, b))
    unpin(edit g, a)
    print(collect(edit g))
    print(alive(g, a))
}
