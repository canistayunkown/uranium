// Apply a fixed calibration to each quantity read from a file.
fn main() {
    let offset = arg(1, 3)
    let calibrate = fn(x: int) { return x * 2 + offset }
    var input = open_lines(arg_text(0,"examples/data/stock.txt"))
    while advance(edit input) {
        let row = parse_line(line(input))
        if valid_int(row) {
            print(calibrate(or_int(row,0)))
        } else {
            warn("Invalid value")
            status_code(1)
        }
    }
    if failed(input) { warn("Read failed"); status_code(1) }
}
