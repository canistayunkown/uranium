// Count signed integer keys in first-seen order. Invalid rows are skipped.
fn main() {
    var input = open_lines(arg_text(0, "examples/data/keys.txt"))
    var keys = list_new()
    var counts = dictionary()
    if opened(input) {
        while advance(edit input) {
            let result = parse_line(line(input))
            if valid_int(result) {
                let key = or_int(result, 0)
                if not has_key(counts, key) { push(edit keys, key) }
                let old = lookup(counts, key, 0)
                put(edit counts, key, old + 1)
            } else {
                warn("Expected one signed integer per line. Skipped a malformed row.")
                status_code(1)
            }
        }
    }
    if failed(input) {
        warn("Cannot read keys. Check the file.")
        status_code(1)
    } else {
        for j in 0..size(keys) {
            let id = item(keys,j)
            write_int(id)
            write_text(" ")
            print(lookup(counts,id,0))
        }
    }
}
