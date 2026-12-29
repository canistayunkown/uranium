// Land with a downward speed of 2 or less. One turn is one second.
// Change these four numbers to make your own challenge.
fn main() {
    let gravity = 2
    let safe_speed = 2
    var height = 16
    var fuel = 10
    var speed = 0

    print("LAST DROP    /    Uranium")
    print("Maximum safe speed")
    print(safe_speed)
    print("Speed gained per turn from gravity")
    print(gravity)
    print("Spend 0 to 4 fuel each turn. Each unit cancels 1 speed.")
    while height > 0 {
        print("Height, downward speed, fuel")
        print(height)
        print(speed)
        print(fuel)
        print("How much fuel will you burn?")
        let burn = read_int()
        if burn < 0 or burn > 4 or burn > fuel {
            print("Choose 0 to 4, within your fuel supply. Try again.")
        } else {
            fuel -= burn
            speed += gravity - burn
            height -= speed
        }
    }
    if speed <= safe_speed {
        print("LANDED! Fuel left")
        print(fuel)
    } else {
        print("CRASH! Impact speed")
        print(speed)
    }
}
