// A wind field drives a row of independent gliders.
struct Glider {
    east: float
    north: float
    drift: float
}

fn advance(speed: float, dt: float) -> float {
    return speed * dt
}

fn main() {
    let count = arg(0, 513)
    let ticks = arg(1, 96)
    var fleet = batch Glider(count)
    each craft, i in fleet {
        craft.drift = float(i % 11) * 0.125
    }
    let dt = 0.03125
    for t in 0..ticks {
        each craft in fleet {
            craft.east += advance(craft.drift, dt)
            craft.north += craft.east * dt
        }
    }
    if count > 0 {
        print(fleet[count-1].east)
        print(fleet[count-1].north)
    }
}
