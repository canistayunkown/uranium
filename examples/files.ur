// List the entries of a directory, optionally filtering by literal text.
fn main() {
    var folder = open_dir(arg_text(0, "."))
    let filter = arg_text(1, "")
    while next_entry(edit folder) {
        let name = entry_name(folder)
        if has_bytes(name, filter) { write_line(name) }
    }
    if dir_failed(folder) {
        warn("Cannot read directory. Check the path and permissions.")
        status_code(1)
    }
}
