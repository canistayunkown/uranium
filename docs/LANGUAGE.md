# Uranium 1.0.0-rc.1 language reference

Extend the result grammar below with list, dict, set, queue, heap, buffer, shared and weak for named owner transfers. See [memory semantics](MEMORY_MODEL.md) and [library additions](STANDARD_LIBRARY.md).

```text
file        = { "use" name end | [ "pub" ] ( record | function ) }
record      = "struct" name "{" field { separator field } [ separator ] "}"
field       = name ":" numeric
function    = "fn" name "(" [ param { "," param } ] ")" [ "->" scalar ] block
param       = [ "edit" ] name ":" ( scalar | "array" numeric | [ "batch" ] typeName )
typeName    = name [ "." name ]
scalar      = numeric | "text"
numeric     = "int" | "float" | "bool"
block       = "{" { statement end } "}"
statement   = ( "let" | "var" ) name "=" expr
            | "var" name "=" ( "array" numeric | "batch" typeName ) "(" expr ")"
            | access ( "=" | "+=" | "-=" | "*=" | "/=" ) expr
            | call | "print" "(" expr ")" | "return" [ expr ]
            | "if" expr block [ "else" block ] | "while" expr block
            | "for" name "in" expr ".." expr block
            | "each" name [ "," name ] "in" name block
access      = name [ "[" expr "]" ] [ "." name ]
call        = typeName "(" [ arg { "," arg } ] ")"
arg         = expr | "edit" name | name ":" expr
expr        = literal | access | call | "(" expr ")" | ( "-" | "not" ) expr | expr op expr
```

Names use ASCII letters, underscores and digits, starting with a letter or underscore. Case matters. `//` starts a comment. Outside parentheses and brackets, a newline or semicolon ends a statement. A closing brace can end the final statement. Record fields also accept commas. Integers and floats use decimal digits, with digits required on both sides of a decimal point. Boolean literals are `true` and `false`. JSON-escaped UTF-8 string literals support nonzero bytes. A file can contain arbitrary bytes including NUL.

**Precedence** runs from access and calls through unary operators, `* / %`, `+ -`, ordering `< <= > >=`, equality `== !=`, `and`, then `or`. Binary operators associate left. Evaluate operands, named fields and arguments left to right. Boolean operators short circuit. Assignment first resolves the target and checks its index once. Compound assignment reads the old value before evaluating the right side. A range evaluates both bounds once, excludes the upper bound and increments by one. A while condition runs before every iteration.

**Arithmetic** requires matching types. Integer division truncates toward zero. Overflow, zero integer divisors, minimum integer divided or reduced modulo minus one, bad sizes, failed allocation and bad indexes terminate with status 2. Host floating-point behavior applies. `float(int)` converts explicitly. `sqrt(float)` and `abs(float)` return floats. `arg(index, fallback)` reads a zero-based integer argument, `read_int()` reads one line and `seconds()` reads a monotonic timer. I/O and time are confined to main outside each. Front-end errors exit with status 1.

**Names and storage** have block scope. Active locals cannot be shadowed. Only the entry file defines `fn main()`. Use `use motion` for a sibling `motion.ur` and `motion.step(...)` for a public function. Imports are local to their file. Helpers without a result may return early with `return`. All paths of a scalar function must return a value. Use `R()` for zero fill or `R(y: 2, x: 1)` for complete named construction. Records copy by value. A plain batch parameter borrows length and field pointers for reading. An editable record or batch requires `edit` on both sides, a mutable whole binding and no other argument accessing it. Read-only views cannot be upgraded.

**Loops and lifetimes** follow lexical scopes. Fixed storage is created with `var` and released in reverse order on normal exits, including early returns. A zero-length allocation reserves one element per column and permits no indexing. `len` reads the fixed count. Inside `each`, only row fields and iteration-local values can change. Captures are read-only for that loop. Use `for` for indexed reads, shared writes or ordered reductions. Row views cannot escape. Nested each, allocations, non-scalar helper parameters and transitive effects are rejected. Traps and nontermination can still limit optimization. The C backend decides vectorization.


See [concurrency](CONCURRENCY.md) for scheduling.
## Preview additions

A `text` value is an immutable span of bytes. A literal is encoded in UTF-8. A file can include non-UTF-8 data. Text can be bound by `let` and passed to or returned from a helper. The preview excludes mutable text, text record fields and text arrays. The name `text` now denotes a type in parameter and result positions. Check older projects for naming conflicts.

| Expression | Behavior |
|---|---|
| `arg_text(0, "input.txt")` | Get the first command argument, or the fallback if absent. Use in main outside each. |
| `let data = read_file(path)` | Read the complete file in binary mode. Use directly in main at the outermost block. The backing allocation is released when main finishes normally. |
| `len(data)`, `data[i]` | Byte length and an integer byte from 0 to 255. Indexes start at zero. |
| `slice(data, a, b)` | View of bytes starting at a and ending just before b. Both ends must be in range, and a cannot exceed b. No bytes are copied. |
| `find(data, part)` | First matching byte offset, -1 if missing, 0 for the empty sequence. |
| `contains(data, part)` | True when the exact byte sequence occurs. |
| `left == right`, `left != right` | Exact byte equality or inequality. |
| `print(data)` | Write bytes to standard output followed by a newline. Host text-mode newline translation can apply. |

Files are read from the process working directory unless a fully qualified path is supplied. An invalid path, read failure or invalid slice ends execution with a diagnostic and exit code 2. For large data, allow room for the whole file plus buffer growth. Byte slicing may divide a UTF-8 character. No Unicode normalization or case folding is implied.

Use `fn inspect(v: array float)` for read-only access to an existing fixed-size array, or `fn change(edit v: array float)` with `change(edit v)` to mutate it. The function receives the original length and a view of the existing allocation. Arrays cannot escape via a return value. Integers, floats and booleans are supported. Calls reject a second argument accessing the same editable binding. Empty views retain a zero length.

## Readers and byte views

Use `var input = open_lines(path)` inside main. Pass a text path. On Windows, arguments and filenames round-trip through wide system APIs and UTF-8. On Linux, use filesystem bytes, normally UTF-8. File contents can be arbitrary bytes. `opened(input)` indicates a successful open. `failed(input)` includes open failures. Check it again after the loop to distinguish EOF from read failure.

```text
fn main() {
    var input = open_lines(arg_text(0, "examples/data/keys.txt"))
    while advance(edit input) {
        let row = line(input)
        let number = parse_line(row)
        if valid_int(number) {
            print(or_int(number, 0))
        } else {
            warn("Expected a signed integer")
            status_code(1)
        }
    }
    if failed(input) {
        warn("Check the input file")
        status_code(1)
    }
}
```

- `advance(edit input)` returns true for one complete row, including an unterminated last row. LF ends a row. One CR immediately before LF is removed, even across buffer boundaries. All other bytes survive, including NUL, invalid UTF-8 and a bare final CR. Empty files have no rows. Consecutive LFs yield empty rows. A terminal LF adds no extra row. A partial row at a read failure is discarded.
- `line_number(input)` is zero before the first row, then one-based. `line(input)` requires a successful advance. This read-only view expires on **any** subsequent advance of its reader. `byte_count(row)`, `byte_at(row, i)`, `has_bytes(row, text)` and `write_line(row)` check the view. Byte offsets start at zero. An empty query always matches.
- To keep a copy across advances, use `let saved = retain(row)` before moving forward. The copy is ordinary immutable text scoped to that declaration's block. For example, after a successful advance, `let saved = retain(line(input))` followed by `let more = advance(edit input)` and `print(saved)` still prints the first row. Borrowing a row does not copy it. Each reader uses a 16 KiB input block and reusable space proportional to its longest row. Retained copies consume additional memory.
- `parse_int(text)` and `parse_line(row)` accept an optional ASCII sign and at least one decimal digit. Whitespace, trailing bytes and overflow beyond signed 64-bit range yield an invalid result. `valid_int(result)` tests success. `or_int(result, fallback)` returns the value or the supplied fallback. Arguments evaluate eagerly.
- `arg_count()` excludes the executable. `write_int(n)` and `write_text(t)` omit a newline. `write_line(row)` appends LF. RC library programs use binary stdout on Windows. `warn(t)` prints a diagnostic on stderr. `status_code(n)` sets the final status from 0 through 255 without stopping execution. The search app uses status 1 for usage, open or read errors. A detected stdout failure in a library program gives 3. A fatal runtime check gives 2.

## Collections and ownership

Owners are local variables. Use `var` for readers, integer lists and integer dictionaries. They cannot be copied. Only transferable owners may be returned by name. Reads take the name. A mutation requires `edit` and exclusive use in that call. For example, compute `let old = lookup(counts, key, 0)` before `put(edit counts, key, old + 1)`. Nesting that same lookup in the put would borrow the edited object twice. Reader I/O and retained copies live in main. Collections can also be local to helpers. Keep these operations outside `each`.

| Operation | Meaning |
|---|---|
| `var a = list_new()`, `size(a)` | Start empty and query length |
| `push(edit a, x)`, `replace(edit a, i, x)` | Append or replace an existing zero-based item |
| `item(a, i)`, `first_index(a, x)` | Read a value or find the first equal row, with -1 for absence |
| `below(a, limit)` | Count values strictly below limit |
| `edit_batch(edit a, n)` | Optional hint before n edits, n must be nonnegative. A wrong estimate can change performance only |
| `var m = dictionary()`, `put(edit m, key, value)` | Signed integer keys and values. A duplicate replaces its old value |
| `has_key(m, key)`, `lookup(m, key, fallback)` | Test membership or return a value with a default |
| `item_view(a, i)`, `entry_view(m, key)` | Borrow an existing item. `value_of(v)` reads its integer |

Views and parse results use `let`. Views cannot escape to a returned value or mutable storage. Any push, replacement or put on the same collection expires its views, including growth, a write of the same value or a change at another key. Reads and batch hints keep them valid. A missing entry view, expired view or invalid index stops with a source diagnostic. Take an integer copy when you need a stable value.

Normal exits, including early helper returns and handled errors, close readers and release owned buffers in reverse order. Fatal traps terminate the process without unwinding scopes. Allocation failures growing collections or retaining a copy are fatal. Reader allocation failures use the reader error path. Optional index allocation failures fall back to a scan.


## 0.4 language additions

A generic numeric function uses one inferred type parameter. Write `fn bigger[T](a:T,b:T)->T { if a>b { return a }; return b }`. All arguments and the return must use the same parameter. The compiler checks and specializes both int and float bodies, so the operators must work for both. Call `bigger(4,7)` or `bigger(2.5,1.5)`. Convert mixed arguments explicitly.

Declare an enum at file scope with `enum Trend { Down, Flat, Up }`. Bind a value with `var trend = Trend.Flat`. Local enum values support assignment and same-type equality. A match names each variant once. Values carry no payload. Enum types currently stay within their defining module and cannot appear in signatures. See examples/summary.ur.

```text
match trend {
    Up { print("rising") }
    Flat { print("steady") }
    Down { print("falling") }
}
```

Local arithmetic functions use `let scale = fn(x: int) { return x * factor }`. A single numeric parameter and one return expression are required. Free numeric scalars are copied when the function is declared. Subsequent changes to factor have no effect. A let alias can call the same closure. Storage capture, I/O, user-function calls, passing a function as a parameter and returning a closure are unsupported. Closures use static expansion without heap captures.

Operation | Contract
---|---
`var s = set_new()`, `include(edit s,x)` | Unique signed integer membership, repeated insertion is idempotent
`cardinality(s)`, `member_of(s,x)` | Return the count or membership boolean
`reserve(edit l,n)`, `reserve_keys(edit m,n)` | Request capacity for n items or distinct keys. Length and contents stay unchanged. Negative or unrepresentable sizes trap. A list capacity change expires list views
`key_count(m)` | Distinct keys
`get_item(l,i)`, `get_key(m,k)` | Checked optional integer, invalid on absence. Inspect with valid_int or or_int
`sort(edit l)` | Ascending in place. Every call expires views. Repeating the call skips the sort if no intervening push or replacement occurred
`lower_bound(l,x)` | First position with value at least x, or size. Explicitly sort after adding or changing values in a multi-element list
`utf8_length(text)` | Optional Unicode scalar count. Invalid sequences, surrogate encodings and overlong forms fail. Byte lengths and slices are unchanged
`sin(x)`, `cos(x)`, `hypot(x,y)` | Native double precision math, angles in radians
`var folder = open_dir(path)` | Local directory cursor owned by main. Check dir_failed after iteration
`next_entry(edit folder)`, `entry_name(folder)` | Iterate nonrecursively in filesystem order, skipping dot and dot-dot. Borrow a basename until the next advance. Use retain to copy it. Windows names are UTF-8, POSIX names are bytes

The existing declaration and statement grammar also admits these forms.

```text
enum-decl   = "enum" name "{" name { separator name } "}"
type-param  = "[" name "]"
match-stmt  = "match" expr "{" { name block } "}"
local-fn    = "let" name "=" "fn" "(" name ":" numeric-type ")" "{" "return" expr "}"
numeric-type = "int" | "float"
```

The optional type parameter follows a function name. The word match is contextual in statement position. A file-local variable may shadow an enum's name. Choose distinct names when accessing variants. Default native builds use one thread. See [concurrency](CONCURRENCY.md) for optional scheduling.
