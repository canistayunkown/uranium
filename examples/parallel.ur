struct Sample { voltage: float, gain: float }

fn main() {
    let n = arg(0, 1000000)
    var data = batch Sample(n)
    each row, i in data {
        row.voltage = float(i)
        row.gain = 0.125
    }
    let start = seconds()
    each row in data {
        row.voltage = row.voltage * row.gain + 1.0
    }
    print(seconds() - start)
    var total = 0.0
    for i in 0..len(data) { total += data[i].voltage }
    print(total)
}
