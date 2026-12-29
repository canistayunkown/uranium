fn damage(power: int, armor: int) -> int {
    if armor >= power {
        return 0
    }
    return power - armor
}

fn main() {
    var health = 100
    for hit in 0..3 {
        health -= damage(20, 5)
        print(health)
    }
}
