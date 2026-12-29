# Memory and lifetimes

## Candidate core

A mutable collection binding owns its backing storage. Use `var` for owners. `let` binds immutable values, text or temporary views. Normal block exits and early helper returns close owned resources in reverse declaration order. Fatal traps terminate the process without full unwinding. External resources such as file readers and directory cursors cannot be returned, shared, stored in graphs or implicitly copied.

A helper can return a local `list`, `dict`, `set`, `buffer`, `heap`, `queue`, `shared` or `weak` by name. The caller must receive it in a fresh `var`. Every return site transfers only its chosen owner. Other owners are destroyed normally. The compiler rejects owner aliases, returned borrowed views and owners embedded in records. Arrays and batches can be borrowed through checked parameters but cannot be returned. This restricted type system supplies the escape proof.

`var b = move(edit a)` moves an integer list, leaving a valid empty source. A view of the old source becomes stale. All outstanding views are checked against an owner-local generation. Do not rely on the address remaining unchanged. `extend(edit a,b)` bulk-copies a distinct list. `pop(edit a)` removes the last integer or yields an absent result. A successful mutation expires views.

## Adaptive placement

- A fixed-size literal array directly in main can use zeroed stack storage. All such arrays together have a conservative 4 KiB cap. Dynamic and escaping collections use the heap.
- `--memory auto` considers scratch arrays in loops with a literal trip count of at least four starting at zero. A private slot belongs to one allocation site in one invocation. The compiler avoids hoisting allocation before a loop that might never run. Reuse clears the entire requested range, including after shrink and growth. Above 256 KiB the slot releases its allocation on block exit. The cap is per slot, not a global memory limit. A function with many sites can retain memory until it returns.
- `--memory heap` disables automatic array stack promotion and reuse. `--memory reuse` also considers loops with unknown bounds. `--disable reuse` turns off pooling separately. `--baseline` disables compiler optimization passes. These flags leave explicit library operations intact. `--report` records storage, line, escape flag and selection reason under `memory`.
- Every slot is local to a stack frame. This permits recursive invocations without an allocator shared across threads. No process-wide object pool is maintained. The threshold is a bounded policy, not a claim of optimality. Reuse can change peak live memory and the point at which an out-of-memory error occurs.

## Explicit advanced modes

`arena_new(n)` owns n zeroed signed 64-bit words. `bump_words(edit arena,k)` reserves k contiguous words and returns the starting offset. Check `arena_left` first. `arena_read` and `arena_write` check against the whole reserved prefix, not individual sub-blocks. Offsets are numeric, local by convention and not pointers. The region frees as a unit. See examples/regions.ur. Native region hooks are covered in [Interoperability](INTEROPERABILITY.md).

`share(edit a)` consumes a list into an immutable snapshot. `clone_shared` creates another strong owner. `downgrade` creates a weak owner. `upgrade` creates a strong owner if possible. Check `live` before `shared_size` or `shared_item`. The last strong owner destroys the payload. The control block lasts until the last weak owner is released. No locks or atomic counters are used. These snapshots cannot cross threads. Payloads contain integers only, so references cannot form cycles.

`sorted_worker(edit a)` transfers a list to a worker and joins before exposing the sorted result. If worker creation fails the caller sorts locally. The source is empty. There is no user-visible simultaneous access to the payload. See [Concurrency](CONCURRENCY.md).

## Experimental managed graph

Only programs that explicitly use graph operations and pass `--managed` include the graph runtime. Ordinary Uranium programs do not carry tracing metadata, barriers or collector startup. This is an explicit local heap for integer payloads with two outgoing edges. It does not trace Uranium variables or the C stack.

`graph_new()` creates the heap. `node(edit g,x)` returns a positive pinned handle. `edge(edit g,from,slot,to)` connects slot 0 or 1. Target 0 clears it. `pin` and `unpin` toggle one root bit per node. `collect(edit g)` synchronously marks the transitive closure of pinned roots and sweeps other nodes, including cycles. The return value is the number released. Unpinned handles held in locals do not keep nodes alive. Test `alive` before `payload`. Handles are local integers. A numeric ID in another graph can name a different node. Freed IDs are never reused within a graph. The handle table retains holes until graph destruction, so its footprint tracks cumulative creations. The mark worklist is intrusive and iterative. There is no concurrent, incremental or generational collector.

These advanced modes remain experimental. There is no GPU allocator or general cross-thread reference counting. No automatic collection of OS resources is delegated to the graph collector.
