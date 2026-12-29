// First matching zero-based catalog row, or -1. One signed key per line.
fn main() {
    var catalog = list_new()
    var queries = list_new()
    var ids = open_lines(arg_text(0,"examples/data/keys.txt"))
    var requests = open_lines(arg_text(1,"examples/data/probes.txt"))
    var ok = opened(ids) and opened(requests)
    while ok and advance(edit ids) {
        let key = parse_line(line(ids))
        ok = valid_int(key)
        if ok { push(edit catalog, or_int(key,0)) }
    }
    while ok and advance(edit requests) {
        let key = parse_line(line(requests))
        ok = valid_int(key)
        if ok { push(edit queries, or_int(key,0)) }
    }
    var count = size(queries)
    if not ok or failed(ids) or failed(requests) {
        warn("Check both files. Each line must contain one signed integer key.")
        status_code(1)
        count = 0
    }
    var rows = array int(count)
    var index = dictionary()
    for j in 0..size(catalog) {
        let id = item(catalog,j)
        if not has_key(index,id) { put(edit index,id,j) }
    }
    for q in 0..count {
        let key = item(queries,q)
        rows[q] = lookup(index,key,-1)
    }
    for j in 0..count { print(rows[j]) }
}
