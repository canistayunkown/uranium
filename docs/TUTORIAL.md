# From a greeting to a data processor

Use the [first build](QUICKSTART.md) as your project. Replace demo/main.ur with the following program and use `.\Uran.cmd run demo` after each change.

```text
fn squares(n: int) -> list {
    var a = list_new()
    for i in 0..n { push(edit a, i*i) }
    return a
}
fn main() {
    let limit = 5
    var values = squares(limit)
    var total = 0
    for i in 0..limit {
        let x = item(values, i)
        if x > 3 { total += x }
    }
    print(total)
}
```

1. **First program.** Start with the greeting. Save a second copy before replacing it.
2. **Bindings.** `limit` stays fixed. `total` changes. Try making total a `let` and read the compiler error, then restore `var`.
3. **Calculations.** The products are 0, 1, 4, 9 and 16. All are signed integers. A decimal such as `1.5` uses float.
4. **Conditions.** The filter keeps 4, 9 and 16. Check that the output is 29. Raise the cutoff to 9 to get 16.
5. **Loops.** The upper bound is exclusive. Set limit to zero and predict the result before running.
6. **Functions.** Read the type before the opening brace to learn what the caller receives. Change `i*i` to `i` to generate consecutive values.
7. **Collections.** `push` grows a list. `edit` gives this call exclusive access. Use `get_item` for an index that may be absent.
8. **Structures.** Declare `struct Point { x: int, y: int }` above the functions. In main, try `let p = Point(x: 3, y: 4)` and `print(p.x*p.x+p.y*p.y)`. Expect 25.
9. **Modules.** Put `pub fn square(x:int)->int { return x*x }` in demo/mathlib.ur. Put `use mathlib` above squares and replace `i*i` with `mathlib.square(i)`.
10. **Errors.** Print `or_int(parse_int("bad"), 7)` inside main. Use `valid_int` when 7 could itself be valid.
11. **Files.** Read [files](../examples/files.ur). Run `.\Uran.cmd run examples/files.ur` in the package root. Check the cursor failure branch before adapting it to a directory of your own.
12. **Lifetimes.** The list survives the helper and is released when main exits. Run [ownership](../examples/ownership.ur) to see the empty source after sharing. Expect 49 and 0.
13. **Generics.** Add `fn bigger[T](a:T,b:T)->T { if a>b { return a }; return b }` and call it with two integers and then two floats. Each call uses one numeric type.
14. **Packages.** Use a fresh project for the [package exercise](PACKAGES.md). Change the library and compare results before and after update.
15. **Concurrency.** Run [worker](../examples/worker.ur). Check the empty source and the first and last values of the sorted result.
16. **Native integration.** Follow [the C boundary](INTEROPERABILITY.md). Inspect the allocation and release hooks together before substituting storage.
17. **Applications.** Build `.\Uran.cmd build examples/files.ur -o files.exe`. Run `.\files.exe examples .ur` to list source files. Try a missing directory and inspect `$LASTEXITCODE`.
18. **Performance.** Run `.\Uran.cmd explain examples/regions.ur --report plan.json`. Compare with `--memory heap` and a different report name. Check both runs still print 18 and 1 before measuring them.
