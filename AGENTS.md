# kjq

[jq](https://github.com/jqlang/jq) in Kova: the filter language, as a library and a command. It behaves as jq 1.8.2 does and follows the design of Blood's [bjq](https://github.com/anomalyco/blood/tree/v0.0.19/apps/bjq). `tools/fetch-upstream.sh` puts both in `upstream/`, read-only references that git ignores, and builds jq.

## Build and test

- `tools/kova` runs `$KOVA`, else `.kova/bin/kova`, else the `kova` on the `PATH`. It must be the Kova release in `kova-version`.
- Learn Kova from `tools/kova doc` (start there; also `doc <topic>`, `doc --search <words>`), `tools/kova --help` and the compiler's errors.
- Run `tools/kova check`, `tools/kova test` and `tools/kova test --release` from the root. `tools/kova build --release` gives no warnings; it builds the command and the C library, `tools/kova build --release cmd/kjq` the command alone.
- After a change to behaviour, build the release program and run `tools/conformance`: jq's own tests, against the list of known failures in `tools/known-failures`. It fails when a test that isn't listed fails, and when a listed one passes: `--update` takes that one out. The list never grows.
- Then run `tools/differential`: random filters and inputs, compared with jq. While kjq knows only part of jq, `--supported` leaves out the rest, and `--only`, `--without` choose what to use (`--features` lists it).
- Then `tools/torture --known <the last release>`: streams of records, broken input and short reads. Run it after any change to reading input or to what stays between records; `--memory <a build of main>` watches the peak too.
- `tools/measure` gives instructions and processor time on real filters, relative to jq and bjq. It needs `tools/fetch-upstream.sh --measure`.
- All of them take another program as an argument.
- Commits follow Conventional Commits (`fix(query): …`), with the why in the body.

## Modules

| Module | Holds | Imports |
|---|---|---|
| `src/query/` | the filter's tokens, grammar and tree | nothing of kjq |
| `src/text/` | functions on text, bytes and numbers alone: number text, `@` formats, dates, string functions | nothing of kjq |
| `src/kind/` | the types of values, as numbers | nothing of kjq |
| `src/value/` | JSON values: reading, comparing, changing, writing | `kind`, `text` |
| `src/eval/` | running a filter: steps, paths, built-ins | those above |
| `src/` | the library's public functions | all |
| `src/c_api/` | the library for C (`c/README.md`); `c/test/run` tests it | `query`, `value`, `eval` |
| `cmd/kjq/` | the command | the library |

## Rules

- Behave as jq does. When a result is in doubt, run jq; don't work it out by hand. A difference kept on purpose has a line in `PORTING.md` with its reason.
- Results are pushed into the next step. No stack of saved states to go back to, no list of a step's results unless the filter asks for an array.
- A value held twice is lent or kept, and what outlives a pass is given to `release` (`src/value/value.kova`). Tests and development builds made with `tools/kova` from the root panic where that was forgotten; release builds don't.
- Input is read as a stream: memory follows the largest single value, not the file.
- Recursion over a value or a filter uses a loop, a bound that fits the stack, or `std::stack::is_low()` before descending. No input may overflow the stack.
- No special case for a benchmark's filter or a test's input.
- `std` only: no dependencies, no `import c`, and `ptr` in `src/c_api/` alone.

## Comments

- A public item gets a doc comment only if it says more than its name and signature.
- Private code gets one where jq's reasoning, or a difference from it, isn't plain from the code.

## Licence

MIT. `LICENSE` keeps jq's and Blood's notices; code taken from another project adds its notice there, and `PORTING.md` says which parts.
