// For each requested threshold, count samples with a value below it.
// The same code works for an 8-bit recording or a grayscale byte raster.
fn main() {
    let samples = read_file(arg_text(0, "samples.raw"))
    let levels = read_file(arg_text(1, "levels.raw"))
    var answers = array int(len(levels))
    let t0 = seconds()
    for q in 0..len(levels) {
        let limit = levels[q]
        var count = 0
        for i in 0..len(samples) {
            if samples[i] < limit {
                count += 1
            }
        }
        answers[q] = count
    }
    let t1 = seconds()
    print(t1 - t0)
    for i in 0..len(answers) { print(answers[i]) }
}
