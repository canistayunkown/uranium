enum Trend { Down, Flat, Up }

fn bigger[T](a: T, b: T) -> T {
    if a > b { return a }
    return b
}

fn main() {
    var unique = set_new()
    var values = list_new()
    var stream = open_lines(arg_text(0,"examples/data/stock.txt"))
    while advance(edit stream) {
        let quantity = parse_line(line(stream))
        if valid_int(quantity) {
            let x = or_int(quantity,0)
            include(edit unique,x)
            push(edit values,x)
        } else {
            warn("Ignoring an invalid quantity")
            status_code(1)
        }
    }
    if failed(stream) {
        warn("Cannot read quantities")
        status_code(1)
    } else {
        let first = or_int(get_item(values,0),0)
        let last = or_int(get_item(values,size(values)-1),0)
        var trend = Trend.Flat
        if last > first { trend = Trend.Up }
        if last < first { trend = Trend.Down }
        match trend {
            Up { print("up") }
            Flat { print("flat or empty") }
            Down { print("down") }
        }
        print(cardinality(unique))
        if size(values) > 0 {
            sort(edit values)
            print(item(values,size(values)/2))
            print(bigger(first,last))
        }
    }
}
