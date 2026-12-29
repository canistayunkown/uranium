// The timed part updates motion only. The other fields model per-entity game state.
struct Body {
    x: float, y: float, vx: float, vy: float
    health: float, armor: float, radius: float, mass: float
    angle: float, spin: float, cooldown: float, scale: float
}

fn main() {
    let n = arg(0, 131072)
    let steps = arg(1, 256)
    var bodies = batch Body(n)
    each b, i in bodies {
        let v = float(i % 257)
        b.x = v
        b.y = v * 0.5
        b.vx = (v - 100.0) * 0.125
        b.vy = (v - 128.0) * 0.25
        b.health = 100.0 + v
        b.armor = v
        b.radius = 2.0
        b.mass = 4.0 + v
        b.angle = v
        b.spin = -v
        b.cooldown = 1.0
        b.scale = 1.0
    }
    let dt = 0.015625
    let start = seconds()
    for step in 0..steps {
        each b in bodies {
            b.vy -= 9.75 * dt
            b.x += b.vx * dt
            b.y += b.vy * dt
        }
    }
    let finish = seconds()

    var motion = 0.0
    var state = 0.0
    for j in 0..n {
        motion += bodies[j].x + 3.0 * bodies[j].y + 5.0 * bodies[j].vx + 7.0 * bodies[j].vy
        state += bodies[j].health + bodies[j].armor + bodies[j].radius + bodies[j].mass
        state += bodies[j].angle + bodies[j].spin + bodies[j].cooldown + bodies[j].scale
    }
    print(finish - start)
    print(motion)
    print(state)
}
