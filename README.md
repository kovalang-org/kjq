# kjq

**jq in pure Kova, 7x faster than the original on 38 public benchmarks, with a C ABI.**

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
v=0.1.1 p=linux-x86_64   # or linux-arm64, macos-arm64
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

In a Kova v0.2.0 package, add the dependency, save the example as `src/main.kova` and run `kova run`.

```sh
kova add https://github.com/kovalang-org/kjq@0.1.1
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

Median of three runs on an AMD Ryzen 5 8600G running Linux, 24 December 2026. To run them yourself, use [`bench/build_vs_run`](https://github.com/kovalang-org/kova/tree/main/bench/build_vs_run) in the Kova repository.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pareto-dark.svg">
  <img src="docs/pareto-light.svg" width="640" alt="Release build and run speeds relative to jq. Figures in the table below.">
</picture>
</p>

Further right means faster to build and higher means faster to run, both relative to jq (C) on logarithmic scales.

Run time is the geometric mean across the 38 benchmarks published by the authors of other jq implementations: 30 from [jaq](https://github.com/01mf02/jaq), 5 from zq and 3 from Blood. gojq and bjq each hit the 120-second CPU limit once, so their run times are lower bounds.

| Program | Language | Compile time | Run time[^wrong] | Compile memory | Correct / 38 |
| --- | --- | ---: | ---: | ---: | ---: |
| **kjq** | Kova | **0.31 s** (1×) | **0.050 s** (1×) | **114 MB** (1×) | 38 |
| [jaq](https://github.com/01mf02/jaq) | Rust | 53.0 s (172×) | 0.172 s (3.43×) | 428 MB (3.75×) | 38 |
| [bjq](https://github.com/anomalyco/blood/tree/v0.0.19/apps/bjq) | Blood | 34.4 s (112×) | ≥ 0.176 s (3.51×) | 673 MB (5.90×) | 32 |
| [jq](https://github.com/jqlang/jq) | C | 12.2 s (40×) | 0.365 s (7.25×) | 96 MB (0.84×) | 37 |
| [gojq](https://github.com/itchyny/gojq) | Go | 3.33 s (11×) | ≥ 0.368 s (7.30×) | 207 MB (1.82×) | 37 |

Times are CPU time, and lower is better; in brackets, how many times kjq's. Compile time is a clean release build, and compile memory the peak of its largest process. jq's `configure` step isn't counted.

[^wrong]: A wrong answer counts as the slowest correct time for that test, so skipping hard tests doesn't help. If we only count the 31 tests everyone gets right, kjq is still the fastest: 2.6× faster than bjq and 7× faster than jq.

<details>
<summary>CPU time of each of the 38 benchmarks, in milliseconds</summary>

The names starting with `zq` and `blood` are queries on JSON files. The others are from jaq.

| Test | kjq | jaq | bjq | jq | gojq |
| --- | ---: | ---: | ---: | ---: | ---: |
| `empty` | **116** | 483 | 222 | 605 | 570 |
| `bf-fib` | **79** | 328 | 358 | 560 | 321 |
| `defs` | **19** | 28 | 33 | failed | 402 |
| `upto` | **1** | 5 | failed | 351 | 124 |
| `reduce-update` | **4** | 8 | 175 | 753 | 556 |
| `reverse` | **15** | 26 | 79 | 362 | 177 |
| `sort` | 95 | **79** | 178 | 407 | 341 |
| `group-by` | **152** | 217 | 453 | 1,483 | 805 |
| `min-max` | **23** | 120 | 111 | 177 | 192 |
| `add` | **113** | 332 | 401 | 411 | 386 |
| `kv` | **35** | 77 | 54 | 105 | 100 |
| `kv-update` | **44** | 94 | 68 | 284 | 221 |
| `kv-entries` | **66** | 367 | 112 | 609 | 528 |
| `ex-implode` | **87** | 456 | failed | 632 | 388 |
| `reduce` | **184** | 505 | >120,000 | 479 | >120,000 |
| `try-catch` | **73** | 204 | 194 | 176 | 218 |
| `repeat` | **61** | 141 | failed | 437 | 399 |
| `from` | **73** | 243 | failed | 476 | 366 |
| `last` | **15** | 20 | 32 | 91 | 85 |
| `pyramid` | 321 | 249 | failed | **229** | 369 |
| `tree-contains` | 108 | **60** | 5,673 | 485 | 148 |
| `tree-flatten` | **2** | 517 | 70 | 194 | 9 |
| `tree-update` | **128** | 292 | 450 | 567 | 501 |
| `tree-paths` | **65** | 104 | 374 | 195 | 398 |
| `to-fromjson` | **6** | 42 | 9 | 242 | 35 |
| `ack` | **83** | 402 | 359 | 317 | 345 |
| `range-prop` | **53** | 252 | 108 | 153 | 124 |
| `cumsum` | **61** | 189 | 215 | 201 | 338 |
| `cumsum-xy` | **88** | 282 | 312 | 293 | 477 |
| `str-slice` | 97 | 101 | 196 | 378 | **87** |
| `zq-tiny` | **23** | 103 | 44 | 119 | 117 |
| `zq-id` | 159 | 1,258 | **81** | 995 | 3,072 |
| `zq-complex` | **589** | 6,196 | 993 | 2,640 | 4,422 |
| `zq-select` | 217 | 1,380 | **85** | 1,120 | 2,743 |
| `zq-select-wide` | 153 | 812 | **76** | 1,210 | 1,739 |
| `blood-levels` | 21 | 181 | **17** | 161 | 431 |
| `blood-select` | 31 | 225 | **19** | 188 | 407 |
| `blood-array` | 35 | 194 | **16** | 275 | 423 |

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

You need a C compiler and [Kova](https://github.com/kovalang-org/kova) v0.2.0. From the repository root:

```sh
curl -fsSL https://raw.githubusercontent.com/kovalang-org/kova/main/install.sh | KOVA_VERSION=0.2.0 sh
tools/kova build --release
tools/kova test --release
```

The build writes the command, header and libraries to `kova-out/release/`. To check the command against jq's own suite, run `tools/fetch-upstream.sh --jq-only` once, then `tools/conformance`.

## License

[MIT](LICENSE). Include [NOTICES](NOTICES) when redistributing the command or libraries.
