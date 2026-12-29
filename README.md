# kjq

**jq in pure Kova, 13x faster than jq on 38 public benchmarks, with a C ABI.**

Filters JSON with the jq language, and passes all 879 cases in jq's `.test` files. The command reads one value at a time by default, so a file of JSON records needn't fit in memory. From C, compile a filter once and reuse it.

## Quick Start

### CLI

Install `kjq` in `~/.local/bin`:

```sh
curl -fsSL https://raw.githubusercontent.com/kovalang-org/kjq/main/install.sh | sh
```

Then, use it:

```sh
printf '%s\n' '"pear,apple"' | kjq 'split(",") | sort[]'
# "apple"
# "pear"
```

### C Library

Each [release](https://github.com/kovalang-org/kjq/releases) has a `kjq-<version>-<platform>.tar.gz` archive with `kjq.h`, static and shared libraries and a `pkg-config` file. You can link it without installing Kova.

```sh
v=0.2.2 p=linux-x86_64   # or linux-arm64, macos-arm64
d=kjq-$v-$p
curl -fLO https://github.com/kovalang-org/kjq/releases/download/v$v/$d.tar.gz
curl -fLO https://github.com/kovalang-org/kjq/releases/download/v$v/SHA256SUMS
sha256sum --ignore-missing -c SHA256SUMS   # macOS: shasum -a 256 --ignore-missing -c SHA256SUMS
tar xzf "$d.tar.gz"
```

Save this as `main.c`:

```c
#include <kjq.h>
#include <stdio.h>

static int32_t show(void *ctx, int32_t status, const char *text, size_t len) {
    (void)ctx;
    FILE *out = status ? stderr : stdout;
    fwrite(text, 1, len, out);
    fputc('\n', out);
    return status != 0;
}

int main(void) {
    const char filter[] = "split(\",\") | sort[]";
    const char json[] = "\"pear,apple\"";
    Kjq *q = kjq_new(0);
    if (!q) return 1;
    int failed = kjq_compile(q, filter, sizeof filter - 1) ||
                 kjq_input(q, json, sizeof json - 1) || kjq_run(q, show, NULL);
    kjq_free(q);
    return failed;
}
```

```sh
cc -std=c11 -I"$d" main.c "$d/libkjq.a" -lm -pthread -o app
./app
```

`kjq_run` calls `show` as each result arrives. `kjq_next` buffers all the results for one input value. See the [C guide](c/README.md) for error messages and stack requirements.

### From Kova

In a Kova v0.3.3 package, add the dependency, save the example as `src/main.kova` and run `kova run`.

```sh
kova add https://github.com/kovalang-org/kjq@0.2.2
```

```kova
import kjq::eval
import std

fn main(io: std::Io) u8 {
    var q = eval::Machine.new()
    q.is_embedded = true
    if q->load("split(\",\") | sort[]", [], [], io).error != null {
        return 1
    }
    let input: eval::Value = q->string("pear,apple")
    let result: !eval::Stop = q->start(input, eval::Machine.print, io)
    q.output->flush(io)
    if result.error != null || q.output.is_broken {
        return 1
    }
    return 0
}
```

## Benchmarks

kjq 0.2.1 with Kova 0.3.2 on 28 December 2026, the others on 27 December. Median of three measurements on an AMD Ryzen 5 8600G running Linux. Wall time with 4 CPUs allowed for builds and 1 CPU for runs. To run them yourself, use [`bench/build_vs_run`](https://github.com/kovalang-org/kova/tree/main/bench/build_vs_run) in the Kova repository.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pareto-dark.svg">
  <img src="docs/pareto-light.svg" width="640" alt="Release build and run speeds by wall time (4 CPUs to build, 1 CPU to run) relative to jq. Figures in the table below.">
</picture>
</p>

Further right means faster to build and higher means faster to run, both relative to jq (C) on logarithmic scales.

Run time is the geometric mean across the 38 benchmarks published by the authors of other jq implementations: 30 from [jaq](https://github.com/01mf02/jaq), 5 from zq and 3 from Blood. gojq and bjq each hit the CPU limit (120 seconds) once, so their run times are lower bounds.

| Program | Language | Build wall time | Run wall time[^wrong] | Compile memory | Correct / 38 |
| --- | --- | ---: | ---: | ---: | ---: |
| **kjq** | Kova | **0.233 s** (1×) | **0.0285 s** (1×) | 137 MB (1×) | 38 |
| [jaq](https://github.com/01mf02/jaq) | Rust | 23.7 s (102×) | 0.174 s (6.11×) | 431 MB (3.14×) | 38 |
| [bjq](https://github.com/anomalyco/blood/tree/v0.0.19/apps/bjq) | Blood | 16.1 s (69.1×) | ≥ 0.180 s (6.31×) | 669 MB (4.87×) | 32 |
| [jq](https://github.com/jqlang/jq) | C | 12.2 s (52.2×) | 0.369 s (13×) | **96 MB** (0.701×) | 37 |
| [gojq](https://github.com/itchyny/gojq) | Go | 1.06 s (4.55×) | ≥ 0.372 s (13.1×) | 217 MB (1.58×) | 37 |

Lower is better; in brackets, how many times kjq's. Compile time is a clean release build, and compile memory the peak of its largest process. jq's `configure` step isn't counted.

[^wrong]: A wrong answer costs at least as much wall time as the slowest correct answer for that test, so skipping hard tests doesn't help. If we only count the 31 tests everyone gets right, kjq is still the fastest: 5.0× faster than bjq and 14× faster than jq.

<details>
<summary>Wall time of each of the 38 benchmarks, in milliseconds</summary>

The names starting with `zq` and `blood` are queries on JSON files. The others are from jaq.

| Test | kjq | jaq | bjq | jq | gojq |
| --- | ---: | ---: | ---: | ---: | ---: |
| `empty` | **119** | 557 | 248 | 629 | 610 |
| `bf-fib` | **53** | 330 | 364 | 571 | 331 |
| `defs` | **15** | 28 | 34 | failed | 414 |
| `upto` | **1** | 5 | failed | 351 | 123 |
| `reduce-update` | **3** | 8 | 178 | 750 | 569 |
| `reverse` | **2** | 27 | 82 | 365 | 188 |
| `sort` | **13** | 82 | 176 | 410 | 347 |
| `group-by` | **23** | 217 | 461 | 1,480 | 826 |
| `min-max` | **5** | 119 | 111 | 181 | 193 |
| `add` | **66** | 335 | 408 | 414 | 393 |
| `kv` | **23** | 76 | 54 | 102 | 103 |
| `kv-update` | **32** | 97 | 64 | 287 | 227 |
| `kv-entries` | **52** | 372 | 122 | 622 | 543 |
| `ex-implode` | **79** | 450 | failed | 632 | 389 |
| `reduce` | **116** | 510 | >120,000 | 482 | >120,000 |
| `try-catch` | **45** | 195 | 191 | 180 | 233 |
| `repeat` | **53** | 142 | failed | 440 | 375 |
| `from` | **59** | 236 | failed | 479 | 369 |
| `last` | **9** | 20 | 31 | 91 | 87 |
| `pyramid` | 306 | 244 | failed | **236** | 374 |
| `tree-contains` | 85 | **62** | 5,664 | 479 | 152 |
| `tree-flatten` | **2** | 508 | 69 | 192 | 9 |
| `tree-update` | **108** | 293 | 441 | 577 | 508 |
| `tree-paths` | **49** | 108 | 382 | 198 | 377 |
| `to-fromjson` | **4** | 42 | 9 | 239 | 35 |
| `ack` | **73** | 396 | 340 | 323 | 350 |
| `range-prop` | **44** | 253 | 111 | 157 | 126 |
| `cumsum` | **42** | 187 | 230 | 202 | 344 |
| `cumsum-xy` | **71** | 286 | 320 | 294 | 477 |
| `str-slice` | **9** | 103 | 196 | 416 | 86 |
| `zq-tiny` | **29** | 111 | 49 | 127 | 128 |
| `zq-id` | **62** | 1,284 | 82 | 1,002 | 3,089 |
| `zq-complex` | **376** | 6,152 | 992 | 2,628 | 4,370 |
| `zq-select` | **72** | 1,402 | 88 | 1,106 | 2,731 |
| `zq-select-wide` | **65** | 789 | 78 | 1,244 | 1,738 |
| `blood-levels` | **11** | 182 | 18 | 158 | 434 |
| `blood-select` | **12** | 229 | 19 | 192 | 394 |
| `blood-array` | **15** | 203 | 17 | 277 | 421 |

</details>

## Compatibility

kjq passes all 879 cases in [jq 1.8.2's `.test` files](https://github.com/jqlang/jq/tree/jq-1.8.2/tests). On the same cases:

| Program | Right results |
|---|--:|
| **kjq 0.1.1** | **879** |
| bjq 0.1.2 | 831 |
| gojq 0.12.21 | 770 |
| jaq 3.2.0 | 658 |

A result is right when its values equal those the case expects, or when a filter that jq refuses is refused. Error wording, formatting and exit status don't count. Some of the others' differences from jq are deliberate. Measured on 25 December 2026 with `tools/conformance --values PROGRAM`.

The cases don't include jq's shell scripts: kjq passes `utf8test` and fails `shtest`, which needs jq's bytecode dump and dates in other languages. Beyond jq's tests, some things differ:

- Regular expressions use Kova's linear-time engine. Look-ahead works at the end of a pattern, as in `a(?=b)`. There's no other look-ahead, look-behind or backreference support.
- Very small numbers can compare differently. For instance, `1e-400 == 0` is true in kjq and false in jq.
- The command supports local time and deep recursion, but not every date format or nesting depth that jq accepts. [PORTING.md](PORTING.md) also covers maths, malformed input, filter semantics and diagnostics.

The command has no bytecode to disassemble, so it rejects `--debug-dump-disasm` and `--debug-trace`.

The C API is separate from libjq. Embedded filters can't import files and don't inherit the process environment. They can still exhaust memory or run forever. Run untrusted filters in a separate process with limits.

## Credits

Stephen Dolan and the [jq contributors](https://github.com/jqlang/jq) defined the language. kjq takes its behaviour, tests and built-in definitions from jq. Its evaluator follows Anomaly's [bjq](https://github.com/anomalyco/blood/tree/v0.0.19/apps/bjq) in Blood: each step passes results straight to the next as it produces them.

## Status

The APIs may change before 1.0. Releases cover Linux (x86-64 and arm64) and macOS 15 or later (Apple silicon). The C library needs glibc 2.34 or later on Linux.

Found a bug? Open an issue with the version, your platform, the smallest input that shows it, and what you expected.

### Build From Source

You need a C compiler and [Kova](https://github.com/kovalang-org/kova) v0.3.3. From the repository root:

```sh
curl -fsSL https://raw.githubusercontent.com/kovalang-org/kova/v0.3.3/install.sh | KOVA_VERSION=0.3.3 sh
tools/kova build --release
tools/kova test --release
```

The build writes the command, header and libraries to `kova-out/release/`. To check the command against jq's own suite, run `tools/fetch-upstream.sh --jq-only` once, then `tools/conformance`.

## License

[MIT](LICENSE). Include [NOTICES](NOTICES) when redistributing the command or libraries.
