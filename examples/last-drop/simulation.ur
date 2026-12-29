pub struct Ship {
    height: int
    speed: int
    fuel: int
}

pub fn valid(ship: Ship, burn: int) -> bool {
    return burn >= 0 and burn <= 4 and burn <= ship.fuel
}

pub fn step(edit ship: Ship, burn: int, gravity: int) {
    if not valid(ship, burn) { return }
    ship.fuel -= burn
    ship.speed += gravity - burn
    ship.height -= ship.speed
}
