## kjq 0.2.3

Build from source with Kova 0.4.0.

## kjq 0.2.2

Build from source with Kova 0.3.3.

## kjq 0.2.1

- The command skips fields the filter doesn't read and can copy unchanged JSON straight to compact output. Sorting, arithmetic and counting characters also do less work. On 38 public benchmarks, 0.2.1 built with Kova 0.3.2 runs 1.7x faster than 0.2.0 built with Kova 0.3.0; it takes 0.05 seconds longer to compile.
- With `--seq`, a record separator at the start of a read can cut a value short without crashing the command.
- With `-R` and `-Rs`, line numbers start over at each file. A file that ends partway through a UTF-8 character no longer swallows bytes from the next file.
- Comparisons keep the digits of number literals: `1 == 1.00000000000000002` is false. The line in `$__loc__` is a computed number, as in jq.
- Error locations now follow jq more closely across reads and after comments. kjq replaces malformed UTF-8 in filters and file names as jq does.
- Build from source with Kova 0.3.2. In Kova, pass `io` to `Machine->place` and the file and `io` to `Reader->lines_read`, which can now return an I/O error. In place of `Heap->selection`, use `open_array`, `append_item` and `close_array`.

## kjq 0.2.0

- The command reads the environment only when the filter needs it.
- Build from source with Kova 0.3.0. The C header is unchanged. Kova callers can drop `import kjq::c_api`: the C bindings are now private to the package. The `eval::Host.on_result` callback still takes the same arguments; spell its type `c fn` instead of `export fn`.
