// Print matching raw lines. The reader owns the current bytes.
fn main() {
    if arg_count() != 2 {
        warn("Usage: search FILE PATTERN")
        status_code(1)
    } else {
        var log = open_lines(arg_text(0, ""))
        let pattern = arg_text(1, "")
        if not opened(log) {
            warn("Cannot open input. Check the filename and permissions.")
            status_code(1)
        } else {
            while advance(edit log) {
                let row = line(log)
                if has_bytes(row, pattern) {
                    write_int(line_number(log))
                    write_text(":")
                    write_line(row)
                }
            }
            if failed(log) {
                warn("Read failed. Check the file and available memory.")
                status_code(1)
            }
        }
    }
}
