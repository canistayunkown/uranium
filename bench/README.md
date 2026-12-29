# Reproducing the benchmarks

Use Windows x64, Python 3.10+, GCC and G++ with OpenMP, Clang and Clang++, and Rust with edition 2021 support. Ensure the tools and their runtime libraries are on PATH. For all memory comparisons install Go, a JDK with `javac`, and the .NET 10 SDK. The memory harness records skips for missing optional toolchains. Run from the repository root with a fresh results directory.

```powershell
New-Item -ItemType Directory results
py -3 bench/overdrive/run.py results/suite.json --quick
py -3 bench/memory/run.py results/memory.json --quick
py -3 bench/memory/probe.py results/probe.json
py -3 bench/summary.py results/suite.json results/memory.json
```

Quick mode checks correctness with two warmups and one measured pass. For performance measurements, remove `--quick` from both commands. This gives seven measured passes after two warmups. The probe always executes two warmups and 28 measured invocations. Run one harness at a time on an idle machine. Each command writes its result to the selected file. Use separate directories to keep earlier runs.

## Workloads

- [Integer kernels](overdrive/catalog.py) cover 100 algorithms on two 8,193-byte input patterns. The [generator](overdrive/run.py) emits Uranium, C++ and Rust from the same operations. Every output is compared to a Python reference. Seed 710291 controls inputs and execution order. To inspect generated code run `py -3 bench/overdrive/run.py generate results/generated`.
- [Scratch storage](memory/run.py) compares automatic and heap placement with native and managed alternatives on four size profiles and two seeds. Seed 49221 controls the run order. Each process constructs 2,048 buffers. A Python calculation checks every result. Optional runtimes have distinct startup and JIT costs.
- [Runtime probes](memory/probe.c) measure allocation, release, independent workers and explicit graph collection. Seed 101 determines sample order. Requested versus usable bytes measures allocator rounding on Windows. It cannot establish external fragmentation.

The [timing harness](overdrive/timing.py) records raw wall time, kernel time and peak working set in that order. Times are milliseconds. Peak memory is in bytes where available. The summary reports geometric means of per-case medians for each variant. Compare like workloads on the same hardware. Very short kernels can reach clock resolution. Local CPU tuning affects the results. The JSON includes compiler versions and flags. Review generated data before sharing it.
