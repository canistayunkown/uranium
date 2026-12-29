fn scale(edit data: array float, factor: float) {
    for i in 0..len(data) {
        data[i] *= factor
    }
}

fn average(data: array float) -> float {
    if len(data) == 0 { return 0.0 }
    var total = 0.0
    for i in 0..len(data) {
        total += data[i]
    }
    return total / float(len(data))
}

fn main() {
    var values = array float(4)
    values[0] = 12.5
    values[1] = 25.0
    values[2] = 37.5
    values[3] = 50.0
    scale(edit values, 2.0)
    print(average(values))
}
