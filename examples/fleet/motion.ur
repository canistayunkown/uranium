pub struct Body {
    x: float
    v: float
}

pub fn step(edit bodies: batch Body, dt: float) {
    each b in bodies {
        b.x += b.v * dt
    }
}
