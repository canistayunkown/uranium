use motion

fn main() {
    var fleet = batch motion.Body(4)
    each body, i in fleet {
        body.x = float(i)
        body.v = 2.0
    }
    for frame in 0..4 {
        motion.step(edit fleet, 0.25)
    }
    print(fleet[3].x)
}
