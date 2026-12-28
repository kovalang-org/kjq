# Differences from jq

kjq behaves as jq 1.8.2 built with glibc does, `LC_ALL=C`. What differs on purpose:

## Numbers

- A literal whose last digit lies below 1e-1147483646 isn't rounded to that; both compute with it as 0.
- A literal too small for an `f64`, as `1e-400`, equals 0 and sorts as it; to jq it isn't 0 until something is computed with it.
- `nan` is a number in any case, but not `snan` or `nan` with zeros after it: no one writes them.

## Input

- After "Malformed BOM" the input ends. jq gives that error again at every `input`.
- After a parse error kjq skips the rest of the line. jq skips only the rest of its read, so it can resume in the middle of a long line.
- On a pipe, socket or terminal, a complete JSON value needn't wait for another write. If the LF that jq would count in the same 4,091-byte read hasn't reached kjq's buffer, `input_line_number` and filter errors give one less (possibly 0). With no such LF, both count only the preceding lines. On regular files kjq reads ahead when the number is needed.
- With `--seq --stream`, a number or literal at the top that a record cuts short is given; jq reports it as truncated. A string there is reported as truncated; jq calls it an invalid literal.

## Command line

- `-h` shows kjq's own text. `--build-configuration` and `$JQ_BUILD_CONFIGURATION` say `kjq`.
- A library in a directory whose name isn't UTF-8 is found there; jq looks under the name with U+FFFD in it.
- `--debug-dump-disasm` and `--debug-trace` are unknown options: there is no bytecode.

## Maths

jq takes its functions from the C library. kjq has its own, so that it gives the same on every machine:

- The last digit or two may differ. Next to a zero of a Bessel function or of `lgamma` that is still an absolute distance of about 1e-17, and so more digits.
- `jn(1; -infinite)` is 0, not -0.
- `lgamma_r` gives 1 for the sign at a pole; jq gives the sign of whatever it computed before.

## Text in errors

- A NUL doesn't end the text of a message.

## Dates

jq leaves dates to the C library. kjq has the fields and results that filters use:

- `strftime` has the flags `-`, `_`, `0` and `^`, but no `#`, no width (`%5d`) and none of the modifiers `E` and `O`, which do nothing in the C locale. Such a field stays in the text as it is. `-`, `_` and `0` don't change `%z`, and `^` does change `%P`.
- `strptime` has no `%C`, `%G`, `%g`, `%U`, `%V` and `%W`, and no width or modifiers: the date "does not match format". glibc reads the ISO weeks and then ignores them.
- `strptime` takes the date from `%j` if the month or the day isn't given, whatever the other says. Day 366 of a shorter year is January 1 of the next, where glibc gives a 13th month.
- `strptime` gives the right day of the week in January and February of the year 0.
- The command reads `TZ` (a zone name, file or POSIX rule), or `/etc/localtime` if unset. `localtime`, `strflocaltime` and `strptime("%s")` use that zone. `strftime("%s")` interprets the UTC fields as local standard time, as on glibc. The C library uses UTC instead, so it needs no files or environment.
- As in jq, `TZ` can name a file outside the zone directory, by an absolute path or through `..`. Relative paths start at `TZDIR` (default `/usr/share/zoneinfo`). Use a trusted environment and stable paths: the command checks for a regular file before opening it. It reads at most 1 MiB. Malformed tables and POSIX rules needn't give the same fallback as libc.
- Time counts Unix seconds, ignoring leap-second records (`right/` zones). For a POSIX daylight name without transition rules or a matching file, the command uses current US rules rather than the host's `posixrules`.
- A NUL doesn't end a text or a format.
- `strftime` and `strflocaltime` normalize arrays even when the resulting year is outside the C calendar, where jq can print unnormalized fields. For extreme years the daylight rules use 64-bit calendar arithmetic, so offsets can differ where glibc overflows. `strptime("%s")` rejects seconds too large for a signed 64-bit integer instead of wrapping them.
- Names are always English.

## Regular expressions

jq searches with Oniguruma, which goes back and tries again; kjq with `std::regex`, whose time is linear in the text. What needs going back is an error, and so is what filters hardly use. "… is not supported" names it:

- Lookahead with more of the pattern after it (`(?=a)b`, `(?:a(?=b))+`; at the end of the pattern or of an alternative that ends it, `a(?=b)|c`, it works), any lookahead after a `$` or `\Z` (`a$(?=\n)`), negative lookahead and lookbehind, back references, atomic groups and possessive repeats (`a++`), conditions, calls of groups, `\G`, `\K`, `\X`.
- `(?'name'…)`, `(?#…)`, `\N`, `\O`, `\c`, `\o{…}`, a backslash before a letter without a meaning, a repeat of a repeat without a group between (`a**`), `{,3}`, `[[:^alpha:]]`, and POSIX names as properties (`\p{Alpha}`).
- More than 32 captures, each `$` and `(?=` counting as one, and a pattern too large once its counted repeats are written out.
- The flag `l` is no valid modifier: `std::regex` has no search for the longest match.

What gives another result:

- After an empty match jq goes on by one byte, and finds it again inside a character of several: `"é" | gsub(""; "-")` is `-é--`. Here it is `-é-`.
- `\xE9` is the character U+00E9, not a byte: `\xC3\xA9` is two characters.
- `$` and `\Z` match before a line feed at the end, but what follows them in the pattern is then tried after that line feed: `$\n` doesn't match it, and `$\B` looks at what is beside its end.
- The flag `n` skips empty matches. Where a pattern can match nothing or something and prefers nothing (`a??`, `|a`), jq then takes the something.
- In a repeat that can go round without matching anything, a capture keeps the text of its last round that did; jq may give the empty one after it.
- `^` under `(?m)` also matches after a line feed that ends the text.
- Ignoring case compares one character with one: `ß` is not `ss`. It counts for `\p{Lu}` too.
- Classes follow a newer Unicode. `[:alpha:]`, `[:alnum:]`, `[:lower:]` and `[:upper:]` are made of general categories, and lack some marks and letters in circles; `\w` lacks `²³¹¼½¾`.
- `\v` is a vertical tab and `\pL` a letter; in jq they are the letters written.
- Some malformed patterns get another message, or none (`^*`).

## The filter language

- Brackets, `if`, `def`, `-` and `try` nest at most 1,000 deep, strings in strings 500, where jq stops between 3,000 and 10,000. Longer chains are fine. Libraries import each other at most 200 deep.
- After a syntax error only that one is reported, with jq's hint for it if it has one; jq goes on and may list more.
- All unknown names are listed at once; jq leaves out some that are in arguments or operands.
- Arithmetic on constants is no constant: `{(1+2): 3}` fails when it runs, and a module's metadata can't hold `1+2`.
- "Cannot use … as object key" shows the key as it is written, not its value.
- `$$$$name`, private to jq's own definitions, is refused.
- A filter that defines `error`, `format`, `_plus` and the like doesn't change what `break`, strings and operators do.
- Functions may have more than 4,095 parameters or local functions.

## Running a filter

- When the stack runs low, recursion continues on a new thread with an 8 MiB stack. After 512 such stacks (64 in the C library), the next request gives the error "Recursion too deep", which `try` catches. How many levels fit depends on the filter and the build. The extra stacks alone can take 4 GiB (512 MiB in the C library). If memory or threads run out first, the process can end before `try` gets an error. jq has no such stack limit and can also run out of memory. Tail calls reuse the native stack, so an endless tail call need never reach this limit. `..`, `paths` and `tostream` walk values in loops.
- `path([])`, `[] |= f` and the like are accepted if the input is `[]` too, and so for `{}`: jq tells one empty array from another.
- When a pattern with `?//` binds `$x` inside `|=`, jq can fail with "Paths must be specified as an array". kjq doesn't.
- `first(f)`, `limit($n; f)` and `IN(f)` stop `f` for good. In jq a `?//` in `f` takes that for an error, and goes on with its next pattern: `first(1 as $a ?// $b | 2)` is `2`, `2`.
- The paths of `f` in `f += g`, `f = g` and the like are found up to 1,000 at a time before anything changes, so when a change fails, `debug` or `input` in `f` may have run for more of them.
- Of `path(f)`'s errors, a few name the last value of `f` where jq names the step before, and so a `try` in `f` doesn't see them: `path(try map(.) catch .)`.
