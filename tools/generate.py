"""Random filters, options and inputs for tools/differential.

An input is made from a random shape, and the filter from jq's grammar, knowing that shape: `.a` is written where the input
has an `a`, and a function gets the type it works on. So most filters reach the code behind the type checks; now and then
a wrong type is put in on purpose. Some filters are jq's own tests, changed at random.

To add a built-in, add it to a line of BUILTINS.
"""

import collections
import functools
import json
import random
import re
import oracle

# Lines of `INPUT CALL... -> OUTPUT` under the name of a group. INPUT and OUTPUT are kinds of value (see KINDS); as
# output, `=` is the input's shape, `el` an element's, and `[…]` an array of. The letters of a call's arguments:
#   n number, i small number, s string, v any value, e element of the input, k key of the input, A array, O object
#   f filter on an element, c condition on an element, F filter on the input, C condition on the input, g several results
#   p path expression, P array of paths, a path as an array, r regular expression, l its flags, t time format
#   x an iterated update of a number, X its condition
BUILTINS = """
math
num    acos acosh asin asinh atan atanh cbrt ceil cos cosh erf erfc exp exp10 exp2 expm1 fabs floor gamma j0 j1 -> num
num    lgamma log log10 log1p log2 logb nearbyint rint round significand sin sinh sqrt tan tanh tgamma trunc y0 y1 -> num
num    frexp modf lgamma_r -> [num]
any    atan2(n;n) copysign(n;n) drem(n;n) fdim(n;n) fmax(n;n) fmin(n;n) fmod(n;n) hypot(n;n) jn(i;n) ldexp(n;i) -> num
any    nextafter(n;n) nexttoward(n;n) pow(n;n) remainder(n;n) scalb(n;i) scalbln(n;i) yn(i;n) fma(n;n;n) -> num
num    floor sqrt round abs trunc ceil fabs -> num
any    pow(n;i) nan infinite -> num
num    isinfinite isnan isnormal isfinite -> bool
types
any    type -> str
any    length length length -> num
any    abs -> =
any    not -> bool
any    arrays objects iterables booleans numbers normals finites strings nulls values scalars -> =
str    toboolean -> bool
strnum tonumber -> num
any    tostring tojson tojson -> str
json   fromjson fromjson -> any
any    have_decnum have_literal_numbers -> bool
text
str    ascii_downcase ascii_upcase trim ltrim rtrim ltrimstr(s) rtrimstr(s) trimstr(s) -> str
str    startswith(s) endswith(s) -> bool
str    utf8bytelength -> num
str    explode -> [num]
codes  implode implode -> str
str    split(s) split(s) -> [str]
strs   join(s) join(s) -> str
flat   join(s) -> str
str    index(s) rindex(s) -> num
str    indices(s) -> [num]
str    contains(s) inside(s) -> bool
regex
str    test(r) test(r;l) test(v) -> bool
str    match(r) match(r;l) match(v) capture(r) capture(r;l) capture(v) -> obj
str    [match(r;l)] [match(r;l)] [capture(r;l)] [scan(r)] [scan(r;l)] [splits(r)] [splits(r;l)] split(r;l) -> [any]
str    scan(r) splits(r) -> str
str    sub(r;R) sub(r;R;l) gsub(r;R) gsub(r;R) gsub(r;R;l) -> str
arrays
arr    sort unique reverse sort_by(f) sort_by(f,f) unique_by(f) map(select(c)) -> =
flat   sort unique sort_by(f) -> =
arr    group_by(f) -> [=]
arr    min max min_by(f) max_by(f) first last nth(i) -> el
arr    add any all -> any
arr    any(c) all(c) -> bool
any    any(g;C) all(g;C) isempty(g) -> bool
arrs   flatten flatten(i) transpose combinations [combinations] combinations(i) add -> [any]
arr    flatten -> [any]
arr    contains(A) inside(A) has(i) -> bool
arr    index(e) rindex(e) bsearch(e) -> num
arr    indices(e) indices(A) -> [num]
arr    map(f) [.[]|f] -> [any]
any    range(i) range(i;i) range(i;i;i) [range(i)]|length -> num
any    [range(i;i;i)] [range(i)] [range(i,i;i)] -> [num]
any    [limit(i;g)] [skip(i;g)] [first(g)] [last(g)] [nth(i;g)] [nth(i,i;g)] -> [any]
any    first(g) last(g) nth(i;g) limit(i;g) skip(i;g) add(g) -> any
objects
obj    keys keys_unsorted -> [str]
arr    keys -> [num]
obj    has(k) contains(O) inside(O) -> bool
obj    to_entries -> entries
objs   add -> obj
entries from_entries -> obj
obj    with_entries(select(c)) with_entries(.value|=F) with_entries(.key|=tostring) with_entries(f) map_values(f) -> =
arr    map_values(f) map_values(empty) -> =
key    in(O) in(A) -> bool
paths
any    path(p) [path(p)] [path(p)] [paths] [paths(c)] [path(..)] -> [any]
any    getpath(a) pick(p) getpath(path(p)) [getpath(paths)] -> any
any    setpath(a;v) delpaths(P) del(p) del(p,p) pick(p) delpaths([path(p)]) -> =
any    walk(F) [recurse] [recurse(f)] recurse(.[]?;C) recurse -> any
any    walk(.) -> =
stream
any    [tostream] [tostream]|length fromstream(tostream) [(.)as$d|1|truncate_stream($d|tostream)] -> any
any    [1|truncate_stream([[0],1],[[1,0],2],[[1,0]],[[1]])] [.[]?|tostream] fromstream(1|truncate_stream(g)) -> any
any    [fromstream(tostream)] [limit(i;tostream)] fromstream(tostream|select(length==2)) -> any
loops
any    [i|while(X;x)] [i|limit(5;repeat(x))] [i|limit(4;recurse(x))] [i|recurse(x;X)] -> [num]
any    (i|until(X|not;x)) -> num
sql
any    INDEX(g;F) JOIN(O;F) [JOIN(O;g;F)] [JOIN(O;g;F;F)] -> any
objs   INDEX(f) -> obj
any    IN(g) IN(g;g) -> bool
control
any    error error(v) error(s) error(null) -> any
any    empty -> any
formats
any    @text @json @html @uri @sh @base64 @base32 -> str
str    @html @uri @sh @base64 @base32 -> str
flat   @csv @tsv @sh @html -> str
b64    @base64d @base32d -> str
uri    @urid -> str
any    format(s) format("text") format("csv") format("json") -> str
dates
date   fromdate fromdateiso8601 strptime(t)|mktime -> num
date   strptime(t) strptime("%Y-%m-%dT%H:%M:%SZ") -> [num]
time   todate todateiso8601 strftime(t) strflocaltime(t) strftime(t) -> str
num    gmtime localtime -> [num]
time   gmtime|mktime mktime -> num
io
any    input_line_number [inputs]|length -> num
any    input_filename -> str
any    $ARGS $ARGS.named $ARGS.positional -> any
any    input first(inputs) [inputs] [limit(i;inputs)] $__loc__ -> any
any    debug debug(v) stderr -> =
any    halt halt_error halt_error(i) -> any
any    $ENV.TZ env.TZ $ENV.none (now|type) ($ENV|type) -> str
"""

SYNTAX = {  # each with a filter that has it, to find out whether a program knows it
    "+": "1+1", "-": "1-1", "*": "1*1", "/": "1/1", "%": "1%1",
    "==": "1==1", "!=": "1!=1", "<": "1<1", ">": "1>1", "<=": "1<=1", ">=": "1>=1",
    "and": "true and true", "or": "true or true", "//": "1//1",
    "=": ".a=1", "|=": ".a|=1", "+=": ".a+=1", "-=": ".a-=1", "*=": ".a*=1", "/=": ".a/=1", "%=": ".a%=1", "//=": ".a//=1",
    "if": "if . then 1 else 2 end", "elif": "if . then 1 elif . then 2 else 3 end", "try": "try 1", "catch": "try 1 catch .",
    "reduce": "reduce 1 as $x (0;1)", "foreach": "foreach 1 as $x (0;1)", "label": "label $x|1", "break": "label $x|break $x",
    "def": "def f:1;f", "as": "1 as $x|$x", "destructuring": ". as [$x]|$x", "?//": ". as [$x] ?// $x|$x",
    "..": "..", "slice": ".[1:2]", "interpolation": '"\\(1)"', "comment": "1 #", "$__loc__": "$__loc__", "$ENV": "$ENV",
    "$ARGS": "$ARGS",
}
KEYWORDS = {"if", "then", "elif", "else", "end", "as", "def", "reduce", "foreach", "try", "catch", "label", "and", "or", "import",
            "include", "module", "break", "true", "false", "null", "__loc__"}
ALWAYS = {".", "|", ",", "(", ")", "[", "]", "{", "}", ":", ";", "?", "$", "then", "else", "end", "true", "false", "null", "__loc__"}
# What gives another answer each time or on each machine, and what loads files.
NEVER = {"now", "get_search_list", "get_jq_origin", "get_prog_origin", "builtins", "modulemeta", "import", "include",
         "module", "env", "$ENV"}
SAFE = "$ENV.TZ", "env.TZ", "$ENV.none", "(now|type)", "($ENV|type)"  # and these uses of them are fine: `environment`

OPTIONS = {  # name: (weight, arguments, the filter's variables they set)
    "-r": (4, [], {}), "-j": (1, [], {}), "-a": (2, [], {}), "-S": (3, [], {}), "-s": (3, [], {}), "-n": (3, [], {}), "-e": (1, [], {}),
    "-C": (1, [], {}), "-R": (1, [], {}), "--tab": (1, [], {}), "--indent": (1, ["3"], {}), "--seq": (.5, [], {}),
    "--stream": (1.5, [], {}), "--stream-errors": (.3, [], {}), "--raw-output0": (.5, [], {}),
    "--arg": (1, ["v", "a b"], {"v": "str"}), "--argjson": (1, ["w", "[1,{\"a\":2}]"], {"w": ("arr", "any")}),
    "--args": (.5, ["x", "1"], {}), "--jsonargs": (.5, ["{\"a\":1}", "null"], {}),
}
INPUTS = {  # sorts of cases that can be left out
    "many-inputs": "several values, one after the other", "odd-numbers": "too large, too long, nan, -0",
    "bad-input": "JSON with mistakes, bytes that aren't UTF-8", "deep": "values nested hundreds of levels",
    "broken": "filters with a word taken out, doubled or replaced", "tests": "jq's own tests, changed",
    "spaces": "white space and comments anywhere",
}


LETTER = r"(?<=[(;,\[|=])[a-zA-Z](?=[);,|\]])"


def rows():
    found, group = [], None
    for line in BUILTINS.strip().split("\n"):
        if "->" not in line:
            group = line
            continue
        left, out = line.split("->")
        first, *calls = left.split()
        found += [(group, first, call, out.strip()) for call in calls]
    return found


def sample(call):
    """A call of BUILTINS with `.` for the letters of its arguments."""
    return re.sub(LETTER, ".", call)


def tokens(text):
    """A filter's (or JSON's) words with their kind; joined, they give the text."""
    pattern = re.compile(r"(?P<space>\s+)|(?P<comment>#[^\n]*)|(?P<field>\.[A-Za-z_]\w*)|(?P<format>@\w+)|(?P<variable>\$(?:\w+::)*[A-Za-z_]\w*)"
                         r"|(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)|(?P<name>(?:[A-Za-z_]\w*::)*[A-Za-z_]\w*)"
                         r"|(?P<op>\?//(?!=)|//=|//|\.\.|[|+\-*/%=!<>]=|.)", re.ASCII | re.DOTALL)
    chunk = re.compile(r'(?:[^"\\]|\\[^(])+', re.DOTALL)
    at, stack = 0, []  # `"` in a string, `(` in a parenthesis
    while at < len(text):
        if stack and stack[-1] == '"':
            if text[at] == '"':
                stack.pop()
                yield "quote", '"'
                at += 1
            elif text.startswith("\\(", at):
                stack.append("(")
                yield "op", "\\("
                at += 2
            elif m := chunk.match(text, at):
                yield "string", m[0]
                at = m.end()
            else:
                yield "string", text[at]
                at += 1
            continue
        if text[at] == '"':
            stack.append('"')
            yield "quote", '"'
            at += 1
            continue
        m = pattern.match(text, at)
        if m[0] == "(":
            stack.append("(")
        elif m[0] == ")" and stack:
            stack.pop()
        yield m.lastgroup, m[0]
        at = m.end()


def features(text):
    """What a filter uses: names of built-ins as `name/arity`, and of syntax as in SYNTAX and ALWAYS."""
    plain = text
    for safe in SAFE:
        plain = plain.replace(safe, "0")
    environment, text = {"environment"} if plain != text else set(), plain
    words = [word for word in tokens(text) if word[0] != "space"]
    found = environment | {"comment"} if any(kind == "comment" for kind, _ in words) else environment
    words = [word for word in words if word[0] != "comment"]
    own = {b for (_, a), (_, b) in zip(words, words[1:]) if a == "def"}
    # Parameters: names between `def f(` and `)`.
    for i, (_, word) in enumerate(words[:-2]):
        if word == "def" and words[i + 2][1] == "(":
            for kind, name in words[i + 3:]:
                if name == ")":
                    break
                own.add(name.lstrip("$"))
    stack, calls = [], []
    for i, (kind, word) in enumerate(words):
        before, after = words[i - 1][1] if i else "", words[i + 1][1] if i + 1 < len(words) else ""
        if word in ("(", "[", "{", "\\(") and kind == "op":
            called = word == "(" and i and words[i - 1][0] == "name" and before not in KEYWORDS
            stack.append([word, 1, before if called else None])
        if kind == "op" and word in (")", "]", "}") and stack:
            _, count, name = stack.pop()
            if name:
                calls.append((name, count))
        if kind == "op":
            if word == ";" and stack:
                stack[-1][1] += 1
            found.add("interpolation" if word == "\\(" else "slice" if word == ":" and stack and stack[-1][0] == "[" else word)
        elif kind == "format" or word in ("$ENV", "$__loc__", "$ARGS"):
            found.add(word)
        elif kind == "name":
            key = stack and stack[-1][0] == "{" and before in ("{", ",")
            if key or before in ("def", ".", "$"):
                continue
            if word in KEYWORDS:
                found.add(word)
                if word == "as" and after in ("[", "{"):
                    found.add("destructuring")
            elif after != "(":
                calls.append((word, 0))
    return found | {f"{name}/{arity}" for name, arity in calls if name not in own}


def groups():
    """Names that stand for several features."""
    found, helpers = collections.defaultdict(set), collections.defaultdict(set)
    for group, _, call, _ in rows():
        names = features(sample(call)) - ALWAYS - SYNTAX.keys()
        (found if len(names) == 1 else helpers)[group] |= names
    # A name that a group only has beside others, as `length` in `[inputs]|length`, belongs to it if to no other.
    alone = set().union(*found.values())
    for group, names in helpers.items():
        found[group] |= names - alone
    return {**found, "builtins": set().union(*found.values()), "syntax": set(SYNTAX), "options": set(OPTIONS), "inputs": set(INPUTS),
            "arithmetic": set("+-*/%"), "comparison": {"==", "!=", "<", ">", "<=", ">="}, "assignment": {n for n in SYNTAX if re.fullmatch(r".*[^=!<>]=|=", n)}}


class Allowed:
    """The features that filters may have. `only` and `without` hold names of features and groups; `limit` stands for
    `limit/2` too."""

    def __init__(self, only=None, without=()):
        self.groups = groups()
        self.all = set().union(*self.groups.values())
        self.only = None if only is None else self.expand(only) | ALWAYS
        self.without = self.expand(without) | NEVER

    def expand(self, names):
        found = set()
        for name in names:
            if name in self.groups:
                found |= self.groups[name]
            elif name in self.all or name in ALWAYS:
                found.add(name)
            elif these := {f for f in self.all if re.fullmatch(re.escape(name) + r"/\d", f)}:
                found |= these
            else:
                oracle.fail_usage(f"no feature or group {name!r}; --features lists them")
        return found

    def __contains__(self, name):
        plain = re.sub(r"(?<=\w)/\d$", "", name)
        if name in self.without or plain in self.without or name.startswith("_"):
            return False
        return self.only is None or name in self.only or plain in self.only

    def filter(self, text):
        return all(name in self for name in features(text))


def probe(name):
    """The arguments and the filter that tell whether a program has a feature, or None."""
    if name in SYNTAX:
        return [], SYNTAX[name]
    if name in OPTIONS:
        after = name in ("--args", "--jsonargs")
        return ([] if after else [name, *OPTIONS[name][1]]), "."
    if m := re.fullmatch(r"(\w+)/(\d)", name):
        return [], f"empty | {m[1]}" + (f"({';'.join('.' * int(m[2]))})" if m[2] != "0" else "")
    return ([], f"[] | {name}") if name.startswith("@") else None


NUMBERS = "0 1 1 2 3 4 5 -1 -2 10 1.5 -2.5 0.1 0.5 7 100 255 1e3 65 97 1425599507 3.7 1e-5 12345678 1000000".split()
ODD_NUMBERS = """1e1000 -1e1000 100000000000000000001 -9007199254740993 9007199254740993 1.000 1E2 0.10 -0 -0.0 5e-324 1e-400 1.7976931348623157e308
    3.14159265358979323846 1e17 1e18 123456789012 0.00001 1e-7 4294967296 2147483648 -2147483649 1.1e1 0e10 1000000000000000000000000""".split()
STRINGS = ["a", "b", "ab", "abc", "aab", "A", "", "a b", "a,b", "x-y_z 12", "foo bar foo", "éa", "日本語", "😀b", "a\nb", "\t", '"q"', "<&'>", "0",
           "1.5", "-3", " 7 ", "nan", "null", "true", "[1,2]", '{"a":1}', "\0", "2015-03-05T23:51:47Z", "aGVsbG8=", "%41b", "test 123 Test",
           "aXbxc", "a\\b", "ÀÉ", "e\u0301", "\u007f\u0080", "\u2028", "1,2;3", "ababab", "key", "id", "a.b.c", "/x/y/", "  lead", "trail  ",
           "The quick brown fox jumps over the lazy dog", "\b\f\r", "long " * 60, "ααααααααααααααααααααα"]
KEYS = ["a", "a", "b", "b", "c", "d", "id", "name", "key", "value", "x y", "é", "", "if", "$a", "0", "A"]
JSON = ["1", "[1,2]", '{"a":[1,{"b":null}]}', '"x"', " true ", "nan", "", "{", "[1,", "1 2", "'a'", "NaN", "-1e1000", "[1,2]]", '{"a":1,"a":2}', "tru",
        '"\\ud83d"', "0123", "1.50", "[" * 40 + "]" * 40, '{"a" 1}', "{1:2}", "-", "1e", '"a', "[nan]", "\ufeff1"]
BASE64 = ["aGVsbG8=", "aGVsbG8", "YQ==", "YQ", "=", "a", "", "!!!!", "4pyTIMOgIGxhIG1vZGU=", "/+8=", "MFRGG===", "MFRGGZDF", "YWJj ZGVm", "gA=="]
URIS = ["a%20b", "%41", "%C3%A9", "%", "%4", "%zz", "%F0%9F%98%80", "%FF", "a+b", "", "%00", "%e3%81"]
DATES = ["2015-03-05T23:51:47Z", "1969-12-31T23:59:59Z", "2024-02-29T00:00:00Z", "2015-3-5T1:2:3Z", "10000-01-01T00:00:00Z", "2015-03-05", "",
         "2015-02-30T00:00:00Z", "1900-01-01T00:00:00Z", "2015-03-05T23:51:47Z x", "2015-03-05T24:00:60Z", "0001-01-01T00:00:00Z"]
TIMES = ["0", "1425599507", "1425599507.25", "-1", "-62135596800", "1e10", "253402300800", "[2015,2,5,23,51,47,4,63]", "[2024,1,29,0,0,0.5,4,59]",
         "[2015,14,35,25,61,61,0,0]", "[2015,2,5]", "[]", "[2015.7,2.5,5,1,1,1.9,0,0]", '["a",1,2,3,4,5,6,7]', "1e18", "nan", "951782400"]
TIME_FORMATS = ["%Y-%m-%dT%H:%M:%SZ", "%A, %B %d, %Y", "%a %b %e", "%j %U %w", "%H:%M:%S", "%I:%M %p", "%s", "%D %T", "%y", "%Z", "%z", "%%", "",
                "%c", "%u %V %G", "%Y %j", "%d/%m/%Y", "%F", "%R", "%n%t", "%C", "%h", "%Q", "%"]
REGEX_ATOMS = ["a", "b", "ab", ".", "[a-z]", "[^a]", "\\d", "\\w", "\\s", "\\b", "^", "$", "(a)", "(b)?", "(?<n>a)", "(?<m>[a-z]+)", "(?<n>x)?", "(?:a|b)",
               "a|b", "|", "", "é", "😀", "x*", "(?=b)", "(?!a)", "(?<=a)", "(?<!b)", "\\1", "(?i)A", "\\p{L}", "\\p{Lu}", "[[:alpha:]]", "\\.", " ", ",",
               "\\n", "(", "[", "*", "\\h", "[[:digit:]]+", "\\A", "\\z", "\\S+", "\\W", "\\D", "(a|ab)(c|bcd)?", "(?>a+)", "\\x61", "\\u0061", "o", "foo", "\\B", "\\G", "\\K",
               "[a-c&&b]", "a{2}", "(?#c)", "(?m:.)", "[\\w-]+"]
REGEX_TIMES = ["", "", "", "", "*", "+", "?", "*?", "+?", "??", "{1,2}", "{2}", "{,2}", "{1,}?", "++"]
FLAGS = ["g", "g", "i", "gi", "x", "n", "gn", "s", "l", "p", "gx", "", "null", "q", "gg", "sg", "m", "gin"]
SIMPLE = {"null": "null", "bool": "true", "num": "1", "str": '"a"', "arr": "[]", "obj": "{}"}
KINDS = {  # of a call's input and output: the shape of a value of that kind; those with None are made by Generator.special
    "any": "any", "num": "num", "str": "str", "bool": "bool", "arr": ("arr", "any"), "obj": ("obj", ()), "nums": ("arr", "num"),
    "strs": ("arr", "str"), "flat": ("arr", "scalar"), "arrs": ("arr", ("arr", "scalar")), "strnum": "str",
    "objs": ("arr", ("obj", (("a", "num"), ("b", "str")))), "entries": ("arr", ("obj", (("key", "str"), ("value", "any")))),
    "json": None, "b64": None, "uri": None, "date": None, "time": None, "codes": None, "key": None,
}
TAGS = "null", "bool", "num", "str", "arr", "obj"
PIPE, COMMA, ALTERNATIVE, ASSIGN, OR, AND, COMPARE, ADD, MULTIPLY, TERM = range(10)

E = collections.namedtuple("E", "text level shape")  # a filter, its operator's precedence, its result's shape
Case = collections.namedtuple("Case", "options filter input")  # options: tuples, each an option and its arguments


def tag(shape):
    return shape if isinstance(shape, str) else shape[0]


def element(shape):
    if tag(shape) == "arr":
        return shape[1]
    if tag(shape) == "obj" and shape[1]:
        return shape[1][0][1]
    return "any"


def fits(shape, want):
    return want is None or tag(shape) == want or tag(shape) == "scalar" and want in ("num", "str")


def quoted(text, escaped=False):
    """A string as jq and JSON write it; `escaped`, with `\\u` for what isn't ASCII."""
    return json.dumps(text, ensure_ascii=escaped).replace("\x7f", "\\u007f")


@functools.lru_cache(4096)
def reached(shape, depth=3):
    """The steps from a value to the values inside, with their shapes: `(("a", 0), "num")` is `.a[0]`."""
    found = [((), shape)]
    if depth and tag(shape) == "obj":
        found += [((key, *steps), end) for key, inner in shape[1] for steps, end in reached(inner, depth - 1)]
    elif depth and tag(shape) == "arr":
        found += [((step, *steps), end) for step in (0, -1, None) for steps, end in reached(shape[1], depth - 1)]
    return found


class Generator:
    def __init__(self, allowed):
        self.allowed = allowed
        self.rows = [row for row in rows() if allowed.filter(sample(row[2]))]
        self.tests = [(test.filter, test.input) for test in oracle.tests() if allowed.filter(test.filter)] if "tests" in allowed else []
        self.words = [word for name in sorted(allowed.all) if name in allowed and (word := re.sub(r"(?<=\w)/\d$", "", name))
                      and not name.startswith("-") and name not in INPUTS and name not in ("slice", "destructuring", "interpolation", "comment")]
        productions = [  # weight, function, the results it can give, what it needs
            (18, self.call, None, ()), (3, self.pipe, None, ()), (1.2, self.comma, None, ()), (4, self.operator, "num str arr obj bool", ()),
            (1.2, self.alternative, None, ("//",)), (1.5, self.condition, None, ("if",)), (1.2, self.reduce, None, ("reduce", "as")),
            (1.2, self.foreach, None, ("foreach", "as")), (1.4, self.bind, None, ("as",)), (1.2, self.destructure, None, ("as", "destructuring")),
            (1.4, self.attempt, None, ("try",)), (.6, self.optional, None, ()), (.8, self.label, None, ("label", "break")),
            (1.3, self.define, None, ("def",)), (3, self.array, "arr", ()), (3, self.object, "obj", ()),
            (2.5, self.interpolate, "str", ("interpolation",)), (3, self.update, None, ()), (1.5, self.slice, "arr str", ("slice",)),
            (.8, self.index, None, ()), (.4, self.descend, None, ("..",)), (.3, self.negate, "num", ()),
        ]
        self.productions = [(weight, make, wants and wants.split()) for weight, make, wants, needs in productions
                            if all(need in allowed for need in needs)]

    # Values, as JSON text.

    def number(self):
        return self.r.choice(ODD_NUMBERS if self.odd and self.r.random() < .12 else NUMBERS)

    def string(self):
        r = self.r
        if r.random() < .85:
            return r.choice(STRINGS)
        return "".join(r.choice("abcABC 012,.-_é日😀\n\"\\/") for _ in range(r.randint(1, 12)))

    def value(self, shape, gap="", surprise=.1, depth=0):
        r = self.r
        if surprise and r.random() < surprise and depth:
            shape = r.choice(("null", "null", "bool", "num", "str", ("arr", "num"), ("obj", (("a", "num"),))))
        kind = tag(shape)
        if kind == "any":
            kind = r.choice(TAGS if depth < 3 else TAGS[:4])
            shape = {"arr": ("arr", r.choice(("num", "str", "any"))), "obj": ("obj", tuple((k, "any") for k in {r.choice(KEYS): 0, "a": 0}))}.get(kind, kind)
        if kind == "scalar":
            kind = r.choice(("num", "num", "str", "str", "bool", "null"))
        if kind == "num":
            return self.number()
        if kind == "str":
            return quoted(self.string(), r.random() < .15)
        if kind == "arr":
            items = [self.value(shape[1], gap, surprise, depth + 1) for _ in range(r.choice((0, 1, 2, 2, 3, 3, 4, 6) if depth < 2 else (0, 1, 2)))]
            return "[" + gap + f",{gap}".join(items) + gap + "]"
        if kind == "obj":
            pairs = [f"{quoted(key)}:{gap}{self.value(inner, gap, surprise, depth + 1)}" for key, inner in shape[1] if r.random() > surprise / 2]
            return "{" + gap + f",{gap}".join(pairs) + gap + "}"
        return "null" if kind == "null" else r.choice(("true", "false"))

    def shape(self, depth=0):
        r = self.r
        kind = r.choices(("obj", "arr", "num", "str", "scalar", "any"), (35, 35, 10, 14, 3, 3) if depth < 2 else (8, 8, 40, 34, 7, 3))[0]
        if kind == "arr":
            return "arr", self.shape(depth + 1)
        if kind == "obj":
            keys = list(dict.fromkeys(r.choice(KEYS) for _ in range(r.choice((1, 2, 2, 3, 4)))))
            return "obj", tuple((key, self.shape(depth + 1)) for key in keys)
        return kind

    def special(self, kind):
        """A value for a kind without a shape, as a filter."""
        r = self.r
        if kind == "time":
            return r.choice(TIMES), "num"
        if kind == "codes":
            return "[" + ",".join(r.choice(("65", "97", "128512", "233", "0", "1114112", "55296", "-1", '"a"', "3.5", "10")) if r.random() < .3
                                  else str(r.randint(65, 122)) for _ in range(r.randint(0, 5))) + "]", ("arr", "num")
        if kind == "key":
            return r.choice((quoted(r.choice(KEYS)), str(r.randint(-1, 3)))), "str"
        return quoted(r.choice({"json": JSON, "b64": BASE64, "uri": URIS, "date": DATES}[kind])), "str"

    # Filters. `expression` picks a production; each returns an E, or None where it doesn't fit.

    def at(self, e, level):
        """The filter where an operand of this precedence stands: in parentheses if it needs them, and rarely not even then."""
        return e.text if e.level >= level or self.r.random() < .03 else f"({e.text})"

    def expression(self, shape, want, size):
        r = self.r
        if r.random() < .05:
            want = r.choice(TAGS)
        while size > 0 and r.random() > .12:
            fitting = [(w, make) for w, make, wants in self.productions if want is None or wants is None or want in wants]
            make = r.choices([f[1] for f in fitting], [f[0] for f in fitting])[0]
            if made := make(shape, want, size - 1):
                return made
            size -= 1
        return self.leaf(shape, want)

    def steps(self, steps):
        r, text = self.r, ""
        for step in steps:
            if step is None:
                text += "[]"
            elif isinstance(step, int):
                text += f"[{step}]"
            elif re.fullmatch(r"[A-Za-z_]\w*", step, re.ASCII) and r.random() < .9:
                text += f".{step}"
            else:
                text += r.choice((f".{quoted(step)}", f"[{quoted(step)}]"))
            if r.random() < .04:
                text += "?"
        return text if text.startswith(".") else "." + text

    def leaf(self, shape, want):
        r = self.r
        found = [E(self.steps(steps), TERM, end) for steps, end in reached(shape) if fits(end, want) or tag(end) == "any"]
        variables = [E(f"${name}", TERM, known) for name, known in self.variables if fits(known, want)]
        pick = r.random()
        if found and pick < .7:
            return r.choice(found)
        if variables and pick < .85:
            return r.choice(variables)
        if want is None and pick < .9:
            return E(".", TERM, shape)
        return self.literal(want)

    def literal(self, want=None):
        r = self.r
        want = want or r.choice(TAGS)
        shape = {"arr": ("arr", r.choice(("num", "str", "scalar"))), "obj": ("obj", tuple((k, "num") for k in {"a": 0, r.choice(KEYS): 0}))}.get(want, want)
        text = self.value(shape, surprise=.05)
        return E(text, TERM if not text.startswith("-") else MULTIPLY, shape)

    def call(self, shape, want, size):
        r = self.r
        fitting = []
        for row in self.rows:
            out = row[3]
            kind = "arr" if out[0] == "[" else {"=": row[1], "el": "any", "entries": "arr"}.get(out, out)
            if want is None or kind == want or kind == "any" and r.random() < .3:
                fitting.append(row)
        if not fitting:
            return None
        here = [row for row in fitting if self.takes(shape, row[1])]  # what the input can be given to as it is
        if here and r.random() < .6:
            special = [row for row in here if row[1] != "any"]
            row = r.choice(self.group(special if special and r.random() < .6 else here))
            subject = E(".", TERM, shape)
        else:
            row = r.choice(self.group(fitting))
            subject = self.subject(shape, row[1], size)
        text = self.fill(row[2], subject.shape, size)
        out = row[3]
        if out == "=":
            result = subject.shape
        elif out == "el":
            result = element(subject.shape)
        elif out[0] == "[":
            result = "arr", {"=": subject.shape}.get(out[1:-1]) or KINDS[out[1:-1]]
        else:
            result = KINDS[out]
        level = PIPE if "|" in re.sub(r"\[.*\]|\(.*\)", "", text) else TERM
        if subject.text == ".":
            return E(text, level, result)
        return E(f"{self.at(subject, COMMA)}{r.choice((' | ', '|'))}{text}", PIPE, result)

    def group(self, fitting):
        """The rows of one group, so that a small group comes as often as a large one, within reason."""
        sizes = collections.Counter(row[0] for row in fitting)
        names = list(sizes)
        name = self.r.choices(names, [min(sizes[n], 25) for n in names])[0]
        return [row for row in fitting if row[0] == name]

    @staticmethod
    def takes(shape, kind):
        if kind == "any":
            return True
        known = KINDS[kind]
        if known is None:
            return False
        if tag(shape) != tag(known) or kind == "strnum":
            return False
        return kind in ("arr", "obj", "num", "str", "bool") or tag(element(shape)) == tag(element(known)) \
            or kind == "flat" and element(shape) in ("num", "str")

    def subject(self, shape, kind, size):
        r = self.r
        known = KINDS[kind]
        if known is None or kind in ("strnum", "flat", "arrs", "objs", "entries", "nums", "strs") and r.random() < .6:
            if kind == "strnum":
                return E(r.choice(('"12"', '"1.50"', '" 7"', '"nan"', '"0x1"', '"-3e2"', '""', '"1 "', "5", '"-0"', '"1e1000"', '"."')), TERM, "str")
            if known is None:
                text, known = self.special(kind)
                return E(text, TERM, known)
            return E(self.value(known, surprise=.08), TERM, known)
        return self.expression(shape, None if kind == "any" else tag(known), size)

    def fill(self, call, shape, size):
        """A call of BUILTINS with its letters replaced by random arguments."""
        return re.sub(LETTER, lambda m: self.argument(m[0], shape, size), call)

    def argument(self, letter, shape, size):
        r = self.r
        inner = element(shape)
        small = min(size, 1)
        if letter == "n":
            return self.expression(shape, "num", small).text
        if letter == "i":
            return str(r.choice((0, 1, 1, 2, 2, 3, 3, 4, 5, -1, -2, 1.5))) if r.random() < .93 else self.leaf(shape, "num").text
        if letter == "s":
            return quoted(r.choice((" ", ",", "a", "b", "", "ab", ", ", "é", "foo"))) if r.random() < .75 else self.expression(shape, "str", small).text
        if letter == "v":
            return self.expression(shape, None, small).text
        if letter == "e":
            return self.value(inner, surprise=.1) if r.random() < .7 else self.expression(shape, None, small).text
        if letter == "k":
            return quoted(r.choice([key for key, _ in shape[1]] if tag(shape) == "obj" and shape[1] else KEYS))
        if letter == "A":
            return self.value(("arr", inner), surprise=.1) if r.random() < .7 else self.expression(shape, "arr", small).text
        if letter == "O":
            return self.expression(shape, "obj", small).text
        if letter == "f":
            return self.expression(inner, None, size).text
        if letter == "c":
            return self.expression(inner, "bool", size).text
        if letter == "F":
            return self.expression(shape, None, size).text
        if letter == "C":
            return self.expression(shape, "bool", size).text
        if letter == "g":
            return self.several(shape, size).text
        if letter == "p":
            return self.path(shape, size).text
        if letter == "a":
            return self.path_value(shape)
        if letter == "P":
            return "[" + ",".join(self.path_value(shape) for _ in range(r.randint(0, 4))) + "]"
        if letter == "r":
            return self.regex() if r.random() < .97 else self.leaf(shape, None).text
        if letter == "R":
            return r.choice(('"x"', '""', '"-\\(.n)-"', '"\\(.m)"', '"a","b"', ".n", "ascii_upcase", '"\\(.)"', "empty", "1", '.n+"!"')) \
                if "interpolation" in self.allowed else quoted(self.string())
        if letter == "l":
            flags = r.choice(FLAGS)
            return flags if flags == "null" else quoted(flags)
        if letter == "t":
            return quoted(r.choice(TIME_FORMATS))
        if letter == "x":
            return r.choice((".+1", ".+1", ".+3", ".+1,.+2"))
        if letter == "X":
            return r.choice((".<5", ".<7", ".!=2 and .<9"))
        raise ValueError(letter)

    def regex(self):
        r = self.r
        return quoted("".join(r.choice(REGEX_ATOMS) + r.choice(REGEX_TIMES) for _ in range(r.choice((1, 1, 2, 2, 3)))))

    def path_value(self, shape):
        r = self.r
        steps = list(r.choice(reached(shape))[0])
        steps = [r.choice((0, 1, '{"start":1}', '{"start":0,"end":1}')) if step is None else step for step in steps]
        if r.random() < .3:
            steps.append(r.choice(("a", 0, 2, -1, "null", "nan", "[0]", "1.5", '{"start":1,"end":null}', "true")))
        return "[" + ",".join(quoted(step) if step in KEYS else str(step) for step in steps) + "]"

    def path(self, shape, size):
        """A path expression, mostly."""
        r = self.r
        pick = r.random()
        if size <= 0 or pick < .45:
            steps, end = r.choice(reached(shape))
            return E(self.steps(steps), TERM, end)
        first = self.path(shape, size - 1)
        if pick < .55:
            second = self.path(first.shape, size - 1)
            return E(f"{self.at(first, COMMA)}|{second.text}", PIPE, second.shape)
        if pick < .62:
            return E(f"{first.text},{self.path(shape, size - 1).text}", PIPE, first.shape)
        if pick < .7 and "select/1" in self.allowed:
            return E(f"{self.at(first, COMMA)}|select({self.expression(first.shape, 'bool', size - 1).text})", PIPE, first.shape)
        if pick < .76 and "slice" in self.allowed and tag(first.shape) in ("arr", "any", "null") and first.level == TERM:
            return E(f"{first.text}[{r.choice(('1:', ':1', '0:2', '-1:', ':-1', '1:1', '1.2:2.7'))}]", TERM, first.shape)
        if pick < .8 and "//" in self.allowed:
            return E(f"{self.at(first, ADD)} // {self.at(self.path(shape, size - 1), ADD)}", ALTERNATIVE, first.shape)
        if pick < .85 and "if" in self.allowed:
            return E(f"if {self.expression(shape, 'bool', size - 1).text} then {first.text} else {self.path(shape, size - 1).text} end", TERM, first.shape)
        choices = [text for text in (f"first({first.text})", f"getpath({self.path_value(shape)})", "..", "recurse", "recurse(.[]?)", f"limit(1;{first.text})", "empty",
                                     f"last({first.text})", "paths", "to_entries", "1", "error", f"({first.text})?", f"try {self.at(first, TERM)}", ".[1,0]", "first", "last",
                                     f"reduce (0,1) as $i ({first.text};.)", f"(1 as $x|{first.text})", f"def f: {first.text}; f", "input", "$__loc__", "map(.)", ".[-1:][0]", "nth(1)")
                   if self.allowed.filter(text)]
        return E(r.choice(choices), PIPE, "any") if choices else first

    def several(self, shape, size):
        """A filter that likely has several results."""
        r = self.r
        streams = [E(self.steps(steps), TERM, end) for steps, end in reached(shape) if None in steps]
        if streams and r.random() < .5:
            return r.choice(streams)
        if r.random() < .3 and "range/1" in self.allowed:
            return E(f"range({r.randint(0, 6)})", TERM, "num")
        first, second = self.expression(shape, None, size - 1), self.expression(shape, None, size - 1)
        return E(f"{first.text},{second.text}" if r.random() < .9 else f"{first.text},{self.at(E('error(1)', TERM, 'any'), COMMA)}", PIPE, first.shape)

    def pipe(self, shape, want, size):
        first = self.expression(shape, None, size)
        second = self.expression(first.shape, want, size)
        return E(f"{self.at(first, COMMA)}{self.r.choice((' | ', '|'))}{second.text}", PIPE, second.shape)

    def comma(self, shape, want, size):
        first, second = self.expression(shape, want, size), self.expression(shape, want, size)
        return E(f"{self.at(first, COMMA)}, {self.at(second, ALTERNATIVE)}", COMMA, first.shape)

    def operator(self, shape, want, size):
        r = self.r
        if want is None:
            want = r.choice(("num", "num", "str", "arr", "obj", "bool"))
        operators = {"num": "+-*/%", "str": "+++*", "arr": "++--/", "obj": "++*", "bool": ["and", "or", "==", "!=", "<", "<=", ">", ">="]}[want]
        operators = [op for op in operators if op in self.allowed]
        if not operators:
            return None
        op = r.choice(operators)
        level = {"+": ADD, "-": ADD, "*": MULTIPLY, "/": MULTIPLY, "%": MULTIPLY, "and": AND, "or": OR}.get(op, COMPARE)
        left_want = right_want = {"bool": "bool" if op in ("and", "or") else r.choice(("num", "num", "str", None))}.get(want, want)
        if (want, op) == ("str", "*"):
            right_want = "num"
        if (want, op) == ("arr", "/"):
            left_want = right_want = "str"
        left, right = self.expression(shape, left_want, size), self.expression(shape, right_want, size)
        right_text = str(r.randint(-1, 4)) if (want, op) == ("str", "*") else self.at(right, level + 1)
        gap = r.choice((" ", " ", "")) if op not in ("and", "or", "/") else " "
        result = ("arr", "str") if op == "/" and want == "arr" else {"bool": "bool"}.get(want, left.shape)
        return E(f"{self.at(left, level if level != COMPARE else ADD)}{gap}{op}{gap}{right_text}", level, result)

    def alternative(self, shape, want, size):
        first, second = self.expression(shape, want, size), self.expression(shape, want, size)
        return E(f"{self.at(first, ASSIGN)} // {self.at(second, ALTERNATIVE)}", ALTERNATIVE, first.shape)

    def condition(self, shape, want, size):
        r = self.r
        test, first, second = self.expression(shape, "bool", size), self.expression(shape, want, size), self.expression(shape, want, size)
        middle = f" elif {self.expression(shape, None, size).text} then {self.literal(want).text}" if r.random() < .2 and "elif" in self.allowed else ""
        last = "" if r.random() < .15 else f" else {second.text}"
        return E(f"if {test.text} then {first.text}{middle}{last} end", TERM, first.shape)

    def scoped(self, variables, make):
        kept = self.variables
        self.variables = kept + variables
        try:
            return make()
        finally:
            self.variables = kept

    def variable(self):
        return self.r.choice(("x", "x", "y", "z", "it", "a"))

    def reduce(self, shape, want, size):
        r = self.r
        source = self.several(shape, size)
        start = self.expression(shape, want, 0) if r.random() < .4 else self.literal(want)
        name = self.variable()
        body = self.scoped([(name, source.shape)] * 3, lambda: self.expression(start.shape, want, size))
        begin = "empty" if r.random() < .02 else start.text
        return E(f"reduce {self.at(source, TERM)} as ${name} ({begin}; {body.text})", TERM, body.shape)

    def foreach(self, shape, want, size):
        r = self.r
        source, start, name = self.several(shape, size), self.literal(), self.variable()
        body = self.scoped([(name, source.shape)] * 3, lambda: self.expression(start.shape, None, size))
        text = f"foreach {self.at(source, TERM)} as ${name} ({start.text}; {body.text}"
        result = body.shape
        if r.random() < .5 or want:
            last = self.scoped([(name, source.shape)], lambda: self.expression(body.shape, want, size))
            text, result = f"{text}; {last.text}", last.shape
        return E(text + ")", TERM, result)

    def bind(self, shape, want, size):
        value, name = self.expression(shape, None, size), self.variable()
        body = self.scoped([(name, value.shape)] * 3, lambda: self.expression(shape, want, size))
        return E(f"{self.at(value, TERM)} as ${name} | {body.text}", PIPE, body.shape)

    def pattern(self, shape, depth=0):
        """A pattern that takes a value of this shape apart, and its variables."""
        r = self.r
        kind = tag(shape)
        if kind == "any":
            kind = r.choice(("arr", "obj"))
        if depth and (kind not in ("arr", "obj") or r.random() < .5) or depth > 2:
            name = self.variable()
            return f"${name}", [(name, shape)]
        if kind == "arr" or kind != "obj" and r.random() < .5:
            parts = [self.pattern(element(shape), depth + 1) for _ in range(r.randint(1, 3))]
            return "[" + ", ".join(p[0] for p in parts) + "]", [v for p in parts for v in p[1]]
        fields = r.sample(shape[1], min(len(shape[1]), r.randint(1, 2))) if tag(shape) == "obj" and shape[1] else [("a", "any")]
        texts, variables = [], []
        for key, inner in fields:
            if re.fullmatch(r"[a-z]+", key) and r.random() < .3:
                texts.append(f"${key}")
                variables.append((key, inner))
                if r.random() < .8:
                    continue
                texts[-1] += ": "
            else:
                texts.append(r.choice((quoted(key), f"({quoted(key)})")) + ": " if not re.fullmatch(r"\w+", key, re.ASCII) or key[0] == "0" or r.random() < .2 else f"{key}: ")
            text, more = self.pattern(inner, depth + 1)
            texts[-1] += text
            variables += more
        return "{" + ", ".join(texts) + "}", variables

    def destructure(self, shape, want, size):
        r = self.r
        value = self.expression(shape, r.choice(("arr", "obj")), size)
        text, variables = self.pattern(value.shape)
        while r.random() < .25 and "?//" in self.allowed:
            other, more = self.pattern(r.choice((value.shape, "any", "num")))
            text, variables = f"{text} ?// {other}", variables + more
        body = self.scoped(variables * 2, lambda: self.expression(shape, want, size))
        return E(f"{self.at(value, TERM)} as {text} | {body.text}", PIPE, body.shape)

    def attempt(self, shape, want, size):
        r = self.r
        body = self.expression(shape, want, size) if r.random() < .7 else self.expression("any", None, size)
        text = f"try {self.at(body, TERM)}"
        if r.random() < .7 and "catch" in self.allowed:
            text += " catch " + (r.choice((".", ".", ".", ".", ".", ".", "[.]", "error", "empty")) if r.random() < .9
                                 else self.at(self.expression("str", want, size - 1), TERM))
        return E(text, MULTIPLY, body.shape)

    def optional(self, shape, want, size):
        body = self.expression(shape, want, size)
        return E(f"{self.at(body, TERM)}?", TERM, body.shape)

    def label(self, shape, want, size):
        r = self.r
        source = self.several(shape, size)
        name = r.choice(("out", "f"))
        test = self.expression(source.shape, "bool", size)
        body = r.choice((f"{self.at(source, COMMA)} | if {test.text} then ., break ${name} else . end", f"{self.at(source, COMMA)}, break ${name}, 1",
                         f"(1, break ${name}) as $x | {source.text}", f"reduce {self.at(source, TERM)} as $x (0; ., break ${name})",
                         f"[{source.text}, break ${name}]", f"try ({source.text}, break ${name}) catch 1", f"label $g | {source.text} | break ${name}, 2"))
        return E(f"label ${name} | {body}", PIPE, source.shape)

    def define(self, shape, want, size):
        r = self.r
        body = self.expression(shape, want, size)
        name = r.choice(("f", "f", "g", "map", "length", "h"))
        pick = r.randrange(6)
        if pick == 0:
            return E(f"def {name}: {body.text}; {r.choice((name, f'[{name}, {name}]', f'{name} | {name}'))}", PIPE, body.shape)
        if pick == 1:
            argument = self.several(shape, size)
            use = r.choice(("g", "g | g", "g, g", "[g]", "first(g)", "(g as $x | $x, g)", "def g: 3; g", "path(g)", "g |= 1", "try g catch 0"))
            return E(f"def {name}(g): {use}; {name}({argument.text})", PIPE, argument.shape)
        if pick == 2:
            argument = self.several(shape, size)
            inner = self.scoped([("p", argument.shape)] * 3, lambda: self.expression(shape, want, size))
            return E(f"def {name}($p): {inner.text}; {name}({argument.text})", PIPE, inner.shape)
        if pick == 3:
            return E(r.choice(("def f: if type == \"array\" and length > 1 then .[1:] | f else . end; f", "def f($n): if $n > 0 then $n, f($n - 1) else . end; f(4)",
                               "def f(g): def h: g | if . < 9 then h else . end; h; 1 | f(. + 1)", "def f: def f: 1; f, 2; f", "def f(a; $b): a + $b, b; f(1, 2; 3, 4)",
                               "def f: def g: 3; g; def g: 4; f, g", "def f(x): x | x; 2 | f(. * .)", "def f($a; $b): [$a, $b, a, b]; f(1, 2; 3)",
                               "def f: reduce .[]? as $x (0; . + 1); [f, (.[]? | f)]", "[recurse(if . < 3 then . + 1 else empty end)?]",
                               "def fac: if . <= 1 then 1 else . * (. - 1 | fac) end; [range(8) | fac]", "def f(g; $n): if $n == 0 then . else g | f(g; $n - 1) end; f([.]; 3)")),
                     PIPE, "any")
        if pick == 4:
            other = self.expression(shape, None, size)
            return E(f"{other.text} as $q | def f: {body.text}; f, $q", PIPE, body.shape)
        return E(f"def f: {body.text}; def g(x): x | f; g({self.leaf(shape, None).text})", PIPE, body.shape)

    def array(self, shape, want, size):
        inner = self.several(shape, size) if self.r.random() < .5 else self.expression(shape, None, size)
        return E(f"[{inner.text}]", TERM, ("arr", inner.shape))

    def object(self, shape, want, size):
        r = self.r
        parts, fields = [], []
        for _ in range(r.choice((0, 1, 1, 2, 2, 3))):
            key = r.choice(KEYS)
            pick = r.random()
            known = shape[1] if tag(shape) == "obj" else ()
            plain = [name for name, _ in known if re.fullmatch(r"[A-Za-z]\w*", name, re.ASCII)]
            if pick < .15 and plain:
                key = r.choice(plain)
                parts.append(key)
                fields.append((key, dict(known)[key]))
                continue
            if pick < .22 and self.variables:
                name, inner = r.choice(self.variables)
                parts.append(f"${name}")
                fields.append((name, inner))
                continue
            if pick < .25:
                parts.append(r.choice(("$__loc__", "@base64 \"a\"", quoted(key), '"a\\(1,2)"', "@json \"x\\(.)\": 1", "(1,2|tostring): 3")))
                if not self.allowed.filter("{" + parts[-1] + "}"):
                    parts.pop()
                continue
            value = self.expression(shape, None, size)
            if pick < .35:
                left = f"({self.expression(shape, 'str', size).text})"
            else:
                left = key if re.fullmatch(r"[A-Za-z]\w*", key, re.ASCII) else quoted(key)
            parts.append(f"{left}: {self.at(value, r.choice((ALTERNATIVE, ALTERNATIVE, TERM)))}")
            fields.append((key, value.shape))
        return E("{" + ", ".join(parts) + "}", TERM, ("obj", tuple(dict(fields).items())))

    def interpolate(self, shape, want, size):
        r = self.r
        formats = [f for f in ("@base64", "@json", "@html", "@uri", "@sh", "@csv", "@tsv", "@text", "@base64d", "@base32", "@urid", "@base32d") if f in self.allowed]
        prefix = r.choice(formats) + " " if formats and r.random() < .4 else ""
        text = ""
        for _ in range(r.randint(1, 2)):
            text += quoted(r.choice(("", "a", "é ", "<&>", "\n", "\\", "x=")))[1:-1]
            text += f"\\({self.expression(shape, r.choice((None, 'str', 'num', 'arr')), size).text})"
        return E(f'{prefix}"{text}"', TERM, "str")

    def update(self, shape, want, size):
        r = self.r
        if want and tag(shape) != want and tag(shape) != "any":
            return None
        operators = [op for op in ("=", "|=", "|=", "|=", "+=", "-=", "*=", "/=", "%=", "//=") if op in self.allowed]
        if not operators:
            return None
        op = r.choice(operators)
        left = self.path(shape, size)
        if op == "|=":
            right = r.choice(("empty", "(.,.)", "(1,2)", "null")) if r.random() < .12 else self.at(self.expression(left.shape, None, size), OR)
        elif r.random() < .15:
            right = "(1,2)"
        else:
            right = self.at(self.expression(shape, tag(left.shape) if tag(left.shape) in TAGS else None, size), OR)
        return E(f"{self.at(left, OR)} {op} {right}", ASSIGN, shape)

    def slice(self, shape, want, size):
        r = self.r
        subject = self.expression(shape, want or r.choice(("arr", "str")), size)

        def bound():
            return str(r.choice((0, 1, 2, 3, -1, -2, 1.5, "null", 100, -100))) if r.random() < .9 else self.expression(shape, "num", 0).text
        text = r.choice((f"{bound()}:{bound()}", f"{bound()}:", f":{bound()}"))
        return E(f"{self.at(subject, TERM)}{'' if r.random() < .98 else '.'}[{text}]", TERM, subject.shape)

    def index(self, shape, want, size):
        r = self.r
        subject = self.expression(shape, r.choice(("arr", "obj", None)), size)
        key = r.choice(("0", "-1", "1.7", '"a"', "0,1", "null", "[1]", "{}", "-5", "1e10", "nan")) if r.random() < .6 else self.expression(shape, r.choice(("num", "str")), size).text
        return E(f"{self.at(subject, TERM)}[{key}]", TERM, element(subject.shape)) if self.allowed.filter(key) else None

    def descend(self, shape, want, size):
        texts = [t for t in ("..", "[..]", "[.. | numbers]", "..|scalars", "[..|select(type==\"string\")]", "(..|numbers) |= .+1", "(.. | select(. == null)) = 0", "[..|length?]")
                 if self.allowed.filter(t)]
        return E(self.r.choice(texts), PIPE, "any") if texts else None

    def negate(self, shape, want, size):
        return E(f"-{self.at(self.expression(shape, 'num', size), TERM)}", MULTIPLY, "num")

    # Cases.

    def changed(self, text, times):
        """A filter with words taken out, doubled, replaced or added."""
        r = self.r
        for _ in range(times):
            words = [word for _, word in tokens(text)]
            if not words:
                break
            at = r.randrange(len(words))
            change = r.randrange(5)
            if change == 0:
                del words[at]
            elif change == 1:
                words.insert(at, words[at])
            elif change == 2:
                words[at] = r.choice(words)
            else:
                word = r.choice((r.choice(self.words), r.choice(self.words), self.number(), ".", "(", ")", ",", "[", "]", ":", ";", "{", "}", ".a", "$x", "?", '"'))
                words[at:at + (change == 3)] = [word] if r.random() < .5 else [f" {word} "]
            text = "".join(words)
        return text

    def options(self):
        r = self.r
        names = [name for name in OPTIONS if name in self.allowed]
        chosen = [("-c",)] if r.random() < .85 else []
        self.variables = []
        if names and r.random() < .3:
            for name in dict.fromkeys(r.choices(names, [OPTIONS[name][0] for name in names], k=r.choice((1, 1, 1, 2, 3)))):
                _, arguments, variables = OPTIONS[name]
                chosen.append((name, *arguments))
                self.variables += variables.items()
        return chosen

    def input(self, shape, first=None):
        """Several values of a shape, as bytes."""
        r = self.r
        gap = r.choice(("", "", "", " ", "\n  ", "\t"))
        count = r.choice((2, 3, 4, 5)) if "many-inputs" in self.allowed else 1
        values = [first] if first is not None else []
        values += [self.value(shape, gap, surprise=.12 if i else .03) for i in range(count - len(values))]
        if "many-inputs" in self.allowed and r.random() < .3:
            values.append(self.value(self.shape()))
        if ("--seq",) in self.chosen and r.random() < .8:
            values = [("\x1e" if r.random() < .9 else "") + (value if r.random() < .9 else value[:-1]) for value in values]
        if "deep" in self.allowed and r.random() < .01:
            depth = r.choice((200, 256, 257, 1000, 9999, 10000, 10001))
            values.append(r.choice(("[" * depth + "]" * depth, '{"a":' * depth + "1" + "}" * depth)))
        text = r.choice(("\n", "\n", " ", "\n\n")).join(values) + r.choice(("\n", "\n", ""))
        data = text.encode()
        if self.odd and r.random() < .1:
            data = data.replace(b"null", b"nan", 1)
        if "bad-input" in self.allowed and r.random() < .06:
            for _ in range(r.randint(1, 2)):
                at = r.randint(0, len(data))
                data = data[:at] + r.choice((b"", b",", b"]", b"}", b"[", b"{", b":", b'"', b"\\", b"\x00", b"\xff", b"\xc3", b"\xed\xa0\x80", b"tru", b"-", b"'", b"\x1e", b"#", b"1", b"\xef\xbb\xbf",
                                             b'"\\ud800"', b'"\\u12"', b'"\\x"', b"nan", b"NaN1", b"/")) + data[at + r.choice((0, 0, 1, 5)):]
        return data

    def make(self, seed):
        """The case of a seed, always the same with the same features allowed."""
        r = self.r = random.Random(seed)
        self.odd = "odd-numbers" in self.allowed
        for _ in range(50):
            options = self.chosen = self.options()
            shape, first = self.shape(), None
            if self.tests and r.random() < .15:
                text, first = r.choice(self.tests)
                text = self.changed(text, r.choice((0, 1, 1, 2, 3)))
                shape = r.choice((shape, "any", "num", "str"))
            else:
                text = self.expression(shape, None, r.choice((1, 2, 3, 3, 4, 4, 5))).text
                if len(text) > 500:
                    continue
                if "broken" in self.allowed and r.random() < .06:
                    text = self.changed(text, r.choice((1, 1, 2)))
            if "spaces" in self.allowed and r.random() < .03:
                words = [word for _, word in tokens(text)]
                words.insert(r.randint(0, len(words)), r.choice((" ", "\n", "\t", "\r\n", "# c\n", "# a \\\n b\n", "#\r", "\u00a0")))
                text = "".join(words)
            if "\0" not in text and self.allowed.filter(text):
                return Case(tuple(options), text, self.input(shape, first))
        return Case(tuple(options), ".", self.input(shape))


def reduce_text(text, fails, simple):
    """Shorten a filter or JSON as long as `fails` holds: take out ever smaller runs of words, put what is in brackets, or
    something `simple`, for the whole of it, and last take out single characters."""
    words = [word for _, word in tokens(text)]
    size = max(len(words) // 2, min(len(words), 4))
    while size:
        at = 0
        while at < len(words):
            shorter = words[:at] + words[at + size:]
            if fails("".join(shorter)):
                words = shorter
            elif size > 1 and fails("".join(words[:at] + [simple[0]] + words[at + size:])):
                words[at:at + size] = [simple[0]]
                at += 1
            else:
                at += size if size > 4 else 1
        size = size // 2 if size > 6 else size - 1
    at = 0
    while at < len(words):
        end = closing(words, at)
        candidates = [words[at + 1:end]] if end > at + 1 else []
        candidates += [[new] for new in simple if len(new) < len("".join(words[at:end + 1]))
                       or end == at and len(new) == len(words[at]) and new in simple and words[at].isalnum() and new < words[at]]
        for new in candidates:
            if fails("".join(words[:at] + new + words[end + 1:])):
                words[at:end + 1] = new
                break
        else:
            at += 1
    text = "".join(words)
    if len(text) <= 120:
        at = 0
        while at < len(text):
            if fails(text[:at] + text[at + 1:]):
                text = text[:at] + text[at + 1:]
            else:
                at += 1
    return text


def closing(words, at):
    """Where the bracket or string that opens at a word ends; the word itself if it opens none."""
    pairs = {"(": ")", "[": "]", "{": "}", "\\(": ")", '"': '"', "if": "end"}
    if words[at] not in pairs:
        return at
    stack = [pairs[words[at]]]
    for i in range(at + 1, len(words)):
        if words[i] == stack[-1]:
            stack.pop()
            if not stack:
                return i
        elif words[i] in pairs and (stack[-1] != '"' or words[i] == "\\("):
            stack.append(pairs[words[i]])
    return at
