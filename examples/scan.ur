// Count lines containing an exact, case-sensitive byte sequence.
fn matches(data: text, query: text) -> int {
    var start = 0
    var hits = 0
    for i in 0..len(data) {
        if data[i] == 10 {
            if contains(slice(data, start, i), query) {
                hits += 1
            }
            start = i + 1
        }
    }
    if start < len(data) and contains(slice(data, start, len(data)), query) {
        hits += 1
    }
    return hits
}

fn main() {
    let path = arg_text(0, "examples/data/server.txt")
    let query = arg_text(1, "ERROR")
    let data = read_file(path)
    print("Matching lines")
    print(matches(data, query))
}
