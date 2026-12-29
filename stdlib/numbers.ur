// Included numeric utilities. Copy this module beside main.ur and use numbers.
pub fn smaller[T](x: T, y: T) -> T {
    if x < y { return x }
    return y
}

pub fn larger[T](x: T, y: T) -> T {
    if x > y { return x }
    return y
}

// Clamp a value to an inclusive interval with ordered endpoints.
pub fn clamp[T](x: T, lo: T, hi: T) -> T {
    return larger(lo, smaller(x, hi))
}

// Euclidean length of two coordinates.
pub fn length(x: float, y: float) -> float {
    return hypot(x, y)
}
