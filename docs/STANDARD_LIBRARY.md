# Library guide
[Language tables](LANGUAGE.md) cover numeric, text, input, view, file, directory, list and dictionary operations. The [memory reference](MEMORY_MODEL.md) covers shared values, regions, workers and graphs.

- See [priority](../examples/priority.ur) for `heap_new`, `offer` and `poll`. Inspect optional results before consuming them.
- [Breadth-first search](../examples/path.ur) uses an integer queue. `enqueue` appends, `prepend` adds at the front and `dequeue` removes from the front.
- `buffer_new`, `append_text`, `append_byte` and `buffer_size` build byte strings. `let text = finish(edit buf)` transfers the backing storage without copying the bytes.
- [CSV](../examples/csv.ur) illustrates a restricted numeric format. It does not implement quoted CSV. See [stdlib](../stdlib/main.ur) for the numeric helper example.
