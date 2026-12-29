# Compiler verification

From the repository root, run `py -3 verify.py` with Python 3.10 or later and MinGW-w64 GCC on PATH. It checks the compiler toolchain, runs the expected-output examples and library fixtures, discovers unit tests and compares generated programs against reference results.

For just the unit suite use `py -3 -m unittest discover -s tests -v`. To exercise one example, use `.\Uran.cmd test examples/fleet`. The `.out` files are expected text output and the `.in` file supplies standard input.

On Windows, Clang enables trap-mode undefined-behavior checks and the allocation audit. Use `--asan` only with a toolchain that provides compatible sanitizer runtimes. A filesystem test may skip if the account cannot create symbolic links. A skip leaves that behavior unverified.

The [benchmark sources](../bench/README.md) supply inputs for checksum and sanitizer checks. Run tests from the complete repository. Use a writable temporary directory. Generated native programs run under your account.
