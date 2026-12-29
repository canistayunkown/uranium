"""Closed-form reference for motion.ur."""
def oracle(n, steps):
    # Evaluate the closed form for each distinct starting value.
    dt = 1 / 64
    motion = state = 0.0
    for v in range(257):
        count = n // 257 + (v < n % 257)
        vx = (v - 100) / 8
        vy0 = (v - 128) / 4
        x = v + vx * dt * steps
        y = v / 2 + vy0 * dt * steps - 9.75 * dt**2 * (steps * (steps + 1) // 2)
        vy = vy0 - 9.75 * dt * steps
        motion += count * (x + 3*y + 5*vx + 7*vy)
        state += count * (108 + 3*v)
    return [motion, state]
