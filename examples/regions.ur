fn main() {
    var scratch = arena_new(1024)
    let block = bump_words(edit scratch, 256)
    for j in 0..256 { arena_write(edit scratch, block+j, j*2) }
    print(arena_read(scratch, block+9))
    var count = 0
    for step in 0..1000 {
        var values = array int(1024)
        values[step] = 1
        count += values[0]
    }
    print(count)
}
