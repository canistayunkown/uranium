// Load quantities once. Report the number below a user-supplied limit.
fn main() {
    var items = list_new()
    let threshold = arg(1,10)
    var input = open_lines(arg_text(0,"examples/data/stock.txt"))
    var ok = opened(input)
    while ok and advance(edit input) {
        let row = parse_line(line(input))
        ok = valid_int(row)
        if ok { push(edit items,or_int(row,0)) }
    }
    if ok and not failed(input) {
        print(below(items,threshold))
    } else {
        warn("Use an existing file with one integer quantity per line.")
        status_code(1)
    }
}
