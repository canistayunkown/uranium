// Deterministic stock replay. Arguments: products, writes per batch, batches, seed.
fn main() {
    let n = arg(0,10000)
    let changes = arg(1,1)
    let batches = arg(2,12)
    let seed = arg(3,41)
    var stock = list_new()
    var price = array int(n)
    for i in 0..n { push(edit stock,(i*73+seed)%251) }
    var answers = array int(batches+1)
    var threshold = 64
    answers[0] = below(stock,threshold)
    for t in 0..batches {
        edit_batch(edit stock,changes)
        if n > 0 {
            for j in 0..changes {
                var id = (j*37+seed+t)%n
                if t%4 == 1 { id = seed%n }
                replace(edit stock,id,(j*17+seed+t)%251)
            }
            price[t%n] = 10+t
        }
        if t%5 == 3 { threshold = (threshold+37)%251 }
        answers[t+1] = below(stock,threshold)
    }
    for i in 0..len(answers) { print(answers[i]) }
}
