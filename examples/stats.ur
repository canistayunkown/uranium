// Count ASCII digits and lowercase "e" bytes in a file.
fn digits(data: text) -> int {
    var n = 0
    for i in 0..len(data) {
        if data[i] >= 48 and data[i] <= 57 {
            n += 1
        }
    }
    return n
}

fn main() {
    let data = read_file(arg_text(0, "examples/data/server.txt"))
    var bins = array int(256)
    for i in 0..len(data) {
        bins[data[i]] += 1
    }
    print("Bytes")
    print(len(data))
    print("Digits")
    print(digits(data))
    print("Lowercase e")
    print(bins[101])
}
