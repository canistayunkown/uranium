// Gravity points down. A floor at y = 0 catches falling balls.
struct Ball {
    height: float
    speed: float
}

fn main() {
    var balls = batch Ball(100000)
    each ball, i in balls {
        ball.height = 3.0 + float(i % 10)
    }

    let dt = 1.0 / 120.0
    for frame in 0..240 {
        each ball in balls {
            ball.speed -= 9.81 * dt
            ball.height += ball.speed * dt
            if ball.height < 0.0 {
                ball.height = 0.0
                ball.speed *= -0.8
            }
        }
    }
    print("Height of ball 0 after two seconds")
    print(balls[0].height)
}
