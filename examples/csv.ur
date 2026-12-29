// Sum nonnegative integer fields in simple, unquoted CSV.
fn main() {
    var file = open_lines(arg_text(0,"examples/data/prices.csv"))
    var total = 0
    while advance(edit file) {
        let row = line(file)
        var field = 0
        var has_digits = false
        var ok = true
        var sum = 0
        for i in 0..byte_count(row) {
            let x = byte_at(row,i)
            if x >= 48 and x <= 57 {
                field = field*10+x-48
                has_digits = true
            } else {
                if x != 44 or not has_digits { ok = false }
                sum += field
                field = 0
                has_digits = false
            }
        }
        if ok and has_digits { total += sum + field } else {
            warn("Skipping malformed CSV row")
            status_code(1)
        }
    }
    if failed(file) { warn("Cannot read CSV"); status_code(1) }
    print(total)
}
