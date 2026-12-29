# Handling failure
Use `valid_int` before extracting a fallible integer. `or_int` evaluates the fallback even on success. After enumerating a directory check `dir_failed`. Use `warn` and `status_code(1)` for a recoverable application error. Missing checked values, stale views and bounds violations can terminate execution. Fatal exits do not run general cleanup. There is no exception unwinder.
