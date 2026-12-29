use simulation

fn main() {
    let gravity = 2
    let safe_speed = 2
    var ship = simulation.Ship(height: 16, speed: 0, fuel: 10)
    print("LAST DROP    /    Uranium")
    print("Maximum safe speed")
    print(safe_speed)
    print("Speed gained per turn from gravity")
    print(gravity)
    print("Spend 0 to 4 fuel each turn. Each unit cancels 1 speed.")
    while ship.height > 0 {
        print("Height, downward speed, fuel")
        print(ship.height)
        print(ship.speed)
        print(ship.fuel)
        print("How much fuel will you burn?")
        let burn = read_int()
        if not simulation.valid(ship, burn) {
            print("Choose 0 to 4, within your fuel supply. Try again.")
        } else {
            simulation.step(edit ship, burn, gravity)
        }
    }
    if ship.speed <= safe_speed {
        print("LANDED! Fuel left")
        print(ship.fuel)
    } else {
        print("CRASH! Impact speed")
        print(ship.speed)
    }
}
