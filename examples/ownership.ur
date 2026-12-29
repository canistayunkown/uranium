fn readings(n: int) -> list {
    var data = list_new()
    reserve(edit data, n)
    for i in 0..n { push(edit data, i * i) }
    return data
}

fn main() {
    var samples = readings(8)
    var snapshot = share(edit samples)
    var weak = downgrade(snapshot)
    var restored = upgrade(weak)
    if live(restored) { print(shared_item(restored, 7)) }
    print(size(samples))
}
