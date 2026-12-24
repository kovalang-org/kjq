# kjq for C

kjq as a C library, for C, C++ and every language that calls C. From the root of the repository, with a C compiler:

```sh
tools/kova build --release
```

That writes `kjq.h`, `libkjq.a` and `libkjq.so` to `kova-out/release/`, beside the command. The header says what each function and constant does. Compile with `-Ikova-out/release`, and link with `-lkjq`, or with `libkjq.a -lm -pthread`. On macOS the shared library is `libkjq.dylib`, in the Python example below too. On Linux it needs glibc 2.34 or later. Pass on [`LICENSE`](../LICENSE) and [`NOTICES`](../NOTICES) with every copy of the library.

## From C

```c
#include <kjq.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    const char *filter = ".[] | select(.age > $min) | .name";
    const char *json = "[{\"name\":\"ann\",\"age\":40},{\"name\":\"cy\",\"age\":7},{\"name\":\"bob\",\"age\":50}]";
    char text[256];
    int64_t len;
    Kjq *q = kjq_new(0);
    kjq_set(q, "min", 3, "18", 2);
    if (kjq_compile(q, filter, strlen(filter)) == 0) {
        kjq_input(q, json, strlen(json));
        while ((len = kjq_next(q)) >= 0 && len <= (int64_t)sizeof text) {
            kjq_text(q, text, sizeof text);
            printf("%.*s\n", (int)len, text);
        }
    }
    kjq_free(q);
}
```

The buffer here is for short results. `test/filter.c` takes any length and shows the messages of errors.

`kjq_run` hands each result to a function of yours instead, as soon as it is made, and that function can stop the filter:

```c
static int32_t print_first_ten(void *ctx, int32_t status, const char *text, size_t text_len) {
    int *count = ctx;
    printf("%s%.*s\n", status < 0 ? "error: " : "", (int)text_len, text);
    return ++*count == 10;
}
```

## From Python

```python
import json
from ctypes import CDLL, c_char_p, c_int32, c_int64, c_size_t, c_uint64, c_void_p, create_string_buffer

lib = CDLL("kova-out/release/libkjq.so")
lib.kjq_new.restype, lib.kjq_new.argtypes = c_void_p, [c_uint64]
lib.kjq_free.restype, lib.kjq_free.argtypes = None, [c_void_p]
lib.kjq_set.restype, lib.kjq_set.argtypes = c_int32, [c_void_p, c_char_p, c_size_t, c_char_p, c_size_t]
lib.kjq_compile.restype, lib.kjq_compile.argtypes = c_int32, [c_void_p, c_char_p, c_size_t]
lib.kjq_input.restype, lib.kjq_input.argtypes = None, [c_void_p, c_char_p, c_size_t]
lib.kjq_next.restype, lib.kjq_next.argtypes = c_int64, [c_void_p]
lib.kjq_text.restype, lib.kjq_text.argtypes = c_size_t, [c_void_p, c_void_p, c_size_t]

END = -1  # KJQ_END of kjq.h


class Filter:
    def __init__(self, text: str, **variables):
        self.q = lib.kjq_new(0)
        for name, value in variables.items():
            value = json.dumps(value).encode()
            self.check(lib.kjq_set(self.q, name.encode(), len(name.encode()), value, len(value)))
        self.check(lib.kjq_compile(self.q, text.encode(), len(text.encode())))

    def __del__(self):
        lib.kjq_free(self.q)

    def text(self) -> str:
        length = lib.kjq_text(self.q, None, 0)
        buffer = create_string_buffer(length)
        lib.kjq_text(self.q, buffer, length)
        return buffer.raw.decode()

    def check(self, status: int):
        if status < 0:
            raise ValueError(self.text())

    def run(self, value):
        """The results for a value, one by one. A second `run` ends the first."""
        value = json.dumps(value).encode()
        lib.kjq_input(self.q, value, len(value))
        while (status := lib.kjq_next(self.q)) != END:
            self.check(status)
            yield json.loads(self.text())


adults = Filter(".[] | select(.age > $min) | .name", min=18)
for name in adults.run([{"name": "ann", "age": 40}, {"name": "cy", "age": 7}, {"name": "bob", "age": 50}]):
    print(name)
try:
    list(adults.run([1]))
except ValueError as error:
    print(error)
```

`ctypes` releases the interpreter's lock during a call, so threads with a filter each run at the same time.

## The manner

As kmark's C library: its `c/README.md` says how names, handles, texts, errors, options and threads work. What is kjq's own:

- **Errors have messages**, which `kjq_text` gives like a result, until the next call that gives another.
- **A filter reaches nothing outside**, so one from a stranger can't read what the host can: no files (`import`, `modulemeta`, `~/.jq`) and no output (`debug` and `stderr` only pass their input on). `$ENV` and `env` are empty unless `kjq_set` fills them, `input_filename` is `null`. `input` reads on in the text of `kjq_input`. `halt` ends that input, not the process, and its status is not given; `halt_error` is an error. `now` alone asks for the time. `localtime`, `strflocaltime` and `%s` in `strftime` and `strptime` always use UTC. The library never reads `TZ` or a time zone file.
- **`kjq_next` or `kjq_run`.** `kjq_next` makes all results for one value of the input at the first of them, and they wait in the handle. `kjq_run` holds one at a time and can stop: for filters with many results, or without an end (`repeat`, `range(1e9)`). Both read a value of `1 2 3`, or of a file of lines, when its turn comes.
- **A filter can still use up time and memory.** One that runs on without a result (`last(repeat(1))`) can't be stopped, and one that builds something endless takes memory until the process dies. Give filters you don't trust a process with limits.
- **Stack.** The tests include callers on 128 KiB stacks. When less than 256 KiB remains or the remaining space is unknown, `kjq_compile`, `kjq_next` and `kjq_run` do the parsing or evaluation on a thread of their own while the caller waits. So does `kjq_compile` for filters longer than 32 bytes, and evaluation after a filter has needed extra stack. Each time the evaluator runs low on stack, it can continue on another thread, up to 64 extra stacks of 8 MiB per chain of calls. After that it raises "Recursion too deep". If memory or threads run out first, the process can end instead.

## Test

The library is `src/c_api/`, a module of the package. `c/test/run` builds the library and tests it from C11, C++ and Python, and with Clang's sanitizers. `c/test/jq-tests` then runs jq's own tests through it and compares with the command.
