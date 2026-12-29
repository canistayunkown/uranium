// A room directory. Find the first desk assigned to a room.
fn main() {
    var rooms = list_new()
    for desk in 0..200 { push(edit rooms, (desk*7)%31) }
    var result = array int(33)
    for room in 0..len(result) {
        result[room] = first_index(rooms,room)
    }
    for room in 0..len(result) { print(result[room]) }
}
