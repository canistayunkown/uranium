<p align="center">
  <img src="docs/assets/uran-logo.jpg" width="176" alt="Uranium mascot">
</p>

# Uranium

Uranium is a statically typed programming language that compiles to native executables through C11. Write programs in `.ur` files and use **Uran** to check, run, and build them.

**1.0.0-rc.1**

```text
fn squares(n: int) -> list {
    var values = list_new()
    for i in 0..n {
        push(edit values, i * i)
    }
    return values
}

fn main() {
    var values = squares(8)
    print(item(values, 7))
}
```

This prints `49`. The function transfers its list to the caller. On normal exit, the caller releases the storage automatically.

## Start on Windows

Install Python 3.10+ and MinGW-w64 GCC. Open PowerShell in the repository root.

```powershell
.\Uran.cmd doctor
.\Uran.cmd new hello
.\Uran.cmd run hello
.\Uran.cmd build hello -o hello.exe
.\hello.exe
```

Edit `hello/main.ur` to change the greeting. Use a fresh output name when rebuilding. The [installation guide](docs/INSTALL.md) covers PATH setup, VS Code and experimental Linux support.

## Explore the language

| Example | What to look for |
| --- | --- |
| [Ownership](examples/ownership.ur) | Return a collection and create a shared snapshot |
| [Regions](examples/regions.ur) | Allocate scratch storage and reuse temporary arrays |
| [Fleet](examples/fleet/main.ur) | Import a module and update a batch of records |
| [CSV](examples/csv.ur) | Read numeric fields from a file |
| [Pathfinding](examples/path.ur) | Traverse a grid using a queue |

```powershell
.\Uran.cmd run examples/ownership.ur
.\Uran.cmd run examples/fleet
.\Uran.cmd run examples/csv.ur
```

Ordinary programs use deterministic cleanup. The experimental graph collector requires `--managed`. See [memory and lifetimes](docs/MEMORY_MODEL.md) for ownership rules, cleanup on errors and experimental features.

## Documentation

- [First build](docs/QUICKSTART.md) and [tutorial](docs/TUTORIAL.md)
- [Language reference](docs/LANGUAGE.md) and [standard library](docs/STANDARD_LIBRARY.md)
- [Local packages](docs/PACKAGES.md) and [error handling](docs/ERROR_HANDLING.md)
- [Concurrency](docs/CONCURRENCY.md) and [native integration](docs/INTEROPERABILITY.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)

The compiler lives in [uranc](uranc), the C11 runtime in [runtime](runtime), and reusable Uranium modules in [stdlib](stdlib).

## Verify the compiler

Run `py -3 verify.py` from the repository root. The [public tests](tests/README.md) cover compilation, diagnostics, memory behavior and reference outputs. The [benchmark guide](bench/README.md) explains how to reproduce the workloads, check answers and collect timings.

## License

Uranium is released under the [MIT License](LICENSE).
