struct Particle { h: float, v: float, b: float }

fn main() {
    let kind = arg(0, 0)
    let n = arg(1, 17)
    let rounds = arg(2, 3)
    let seed = arg(3, 41)
    let dump = arg(4, 0)
    var size = n
    if kind == 4 or kind == 5 { size = n*n }
    var p = batch Particle(size)
    var next = array int(size)
    var bins = array int(256)
    var frames = array float(rounds)
    var replay = array int(rounds)
    for i in 0..size {
        let z = (i*73 + seed) % 251
        p[i].h = float(z)
        p[i].v = float((i*31+seed)%127) - 63.0
        p[i].b = 0.0
        next[i] = (i*331+seed)%size
    }
    for t in 0..rounds { replay[t] = (t*37+seed)%11 }
    var total = 0.0
    var score = 0
    var pos = seed % n
    var lives = 3
    let start = seconds()
    for t in 0..rounds {
        if kind == 0 {
            let before = seconds()
            each a in p {
                a.v -= 0.125
                a.h += a.v
                if a.h < 0.0 { a.h = 0.0; a.v *= -0.75 }
            }
            total += p[t%n].h
            frames[t] = seconds() - before
        }
        if kind == 1 {
            each a in p { a.v += a.h * 0.125 }
            each a in p { a.h += a.v * 0.25 }
        }
        if kind == 2 {
            each a in p { a.v += a.h * 0.125 }
            total += p[t%n].v + p[t%n].h
            each a in p { a.h += a.v * 0.25 }
        }
        if kind == 3 {
            let cx = float((seed+t*7)%200)
            for j in 0..len(p) {
                if p[j].h < cx+64.0 and p[j].h+32.0 > cx and p[j].v < 20.0 and p[j].v+16.0 > -20.0 {
                    score += 1
                }
            }
        }
        if kind == 4 {
            for y in 1..n-1 {
                for x in 1..n-1 {
                    let j = y*n+x
                    p[j].b = (p[j-1].h+p[j+1].h+p[j-n].h+p[j+n].h)*0.25
                }
            }
            each a in p { a.h = a.b }
        }
        if kind == 5 {
            for y in 0..n {
                for x in 0..n {
                    var sum = 0.0
                    for k in 0..n { sum += p[y*n+k].h*p[k*n+x].v }
                    p[y*n+x].b = sum
                }
            }
        }
        if kind == 6 {
            for j in 0..len(p) { total += p[j].h }
        }
        if kind == 7 {
            for j in 0..len(next) { bins[next[j]%256] += 1 }
        }
        if kind == 8 {
            for j in 0..n { pos = next[pos]; total += p[pos].h }
        }
        if kind == 9 {
            for j in 0..n {
                if pos < 8 { pos = (pos*3+j+1)%n }
                else { pos = (pos+5)%n }
                score += pos
            }
        }
        if kind == 10 {
            if lives > 0 {
                pos = (pos + replay[t] + n - 5)%n
                each a in p { a.h -= 1.0; if a.h < 0.0 { a.h = 250.0 } }
                if p[pos].h < 3.0 { lives -= 1; p[pos].h = 250.0 }
                else { score += replay[t]+1 }
            } else { pos = seed%n; lives = 3; score -= 50 }
            total += float(score)
        }
    }
    let end = seconds()
    print(end-start)
    print(total)
    print(score)
    print(pos)
    print(lives)
    var digest = 0.0
    for j in 0..size {
        digest += p[j].h + 3.0*p[j].v + 5.0*p[j].b
        if dump == 1 { print(p[j].h); print(p[j].v); print(p[j].b) }
    }
    for j in 0..256 {
        digest += float(bins[j])*float(j+1)
        if dump == 1 { print(bins[j]) }
    }
    print(digest)
    if kind == 0 { for j in 0..rounds { print(frames[j]) } }
}
