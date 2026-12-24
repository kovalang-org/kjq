"""What tools/conformance, tools/differential and tools/measure share: running programs under limits, jq's test files."""

import collections
import os
import re
import resource
import shlex
import shutil
import signal
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
JQ = UPSTREAM / "jq/jq"
TESTS = UPSTREAM / "jq/tests"
KJQ = ROOT / "kova-out/release/kjq"

# The same for every program and machine. `$ENV.PAGER` is in jq's tests.
ENVIRONMENT = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C", "TZ": "UTC", "PAGER": "less"}

REFUSED = 3  # jq's exit status for a filter that doesn't compile

Result = collections.namedtuple("Result", "status out err failure")
Result.__doc__ = "`failure` is None, or how the program was stopped: 'slow', 'too much output' or 'crash: SIG…'."


def fail_usage(message):
    print(f"{Path(sys.argv[0]).name}: {message}", file=sys.stderr)
    sys.exit(2)


def program(command):
    """The argument list of a command, its program made absolute."""
    arguments = shlex.split(command)
    found = shutil.which(arguments[0]) if arguments else None
    if found is None:
        hint = {str(KJQ): "; run tools/kova build --release cmd/kjq", str(JQ): "; run tools/fetch-upstream.sh"}
        fail_usage(f"no program {command!r}" + hint.get(command, ""))
    return [os.path.abspath(found), *arguments[1:]]


class _Alarm(Exception):
    pass


def _ring(*_):
    raise _Alarm


def start_worker():
    """Once in each process that calls `run`, before it: a program that crashes leaves no core, and the soft limits that
    `run` sets for a moment do nothing to this process."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, _ring)
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.SIG_DFL)


def _limit(which, soft):
    old = resource.getrlimit(which)
    hard = old[1]
    try:
        resource.setrlimit(which, (soft if hard == resource.RLIM_INFINITY else min(soft, hard), hard))
    except (ValueError, OSError):  # macOS has no limit on memory
        pass
    return which, old


def run(arguments, stdin, seconds, memory=4 << 30, output=1 << 20):
    """Run a program on the bytes `stdin`, with at most `seconds` (whole) of processor time and `memory` and `output`
    bytes. Its name in front of its messages becomes `jq`.

    posix_spawn starts a program in a fraction of the time subprocess takes with a preexec_fn, and a random comparison
    does little else. The child inherits this process's soft limits, so they are set around the call.
    """
    with tempfile.TemporaryFile() as feed, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        feed.write(stdin)
        feed.seek(0)
        actions = [(os.POSIX_SPAWN_DUP2, file.fileno(), i) for i, file in enumerate((feed, out, err))]
        limits = [_limit(resource.RLIMIT_CPU, seconds), _limit(resource.RLIMIT_AS, memory),
                  _limit(resource.RLIMIT_FSIZE, output)]
        try:
            pid = os.posix_spawn(arguments[0], arguments, ENVIRONMENT, file_actions=actions,
                                 setsigdef=[signal.SIGXCPU, signal.SIGXFSZ, signal.SIGPIPE])
        finally:
            for which, old in reversed(limits):
                resource.setrlimit(which, old)
        failure = None
        try:
            signal.setitimer(signal.ITIMER_REAL, seconds * 20)  # for one that waits; a busy machine needs the room
            _, status = os.waitpid(pid, 0)
            signal.setitimer(signal.ITIMER_REAL, 0)
        except _Alarm:
            os.kill(pid, signal.SIGKILL)
            _, status = os.waitpid(pid, 0)
            failure = "slow"
        code = os.waitstatus_to_exitcode(status)
        if code < 0 and not failure:
            failure = {signal.SIGXCPU: "slow", signal.SIGXFSZ: "too much output"}.get(-code) \
                or f"crash: {signal.Signals(-code).name}"
        texts = []
        for file in out, err:
            file.seek(0)
            texts.append(file.read())
        # Go ignores SIGXFSZ.
        if not failure and len(texts[0]) >= output:
            failure = "too much output"
        return Result(code, texts[0], _rename(arguments[0], texts[1]), failure)


def _rename(path, err):
    name = re.escape(os.path.basename(path).encode())
    return re.sub(rb"^(?:%s|%s|kjq):" % (name, name.split(b"\\-")[0]), b"jq:", err, flags=re.MULTILINE)


Test = collections.namedtuple("Test", "file line refused filter input expected")
Test.__doc__ = "`refused`: jq must not compile the filter; `expected` is then its message, else the results, a line each."


def tests():
    """The tests of jq's .test files, as its --run-tests reads them."""
    if not TESTS.is_dir():
        fail_usage("upstream/jq is missing; run tools/fetch-upstream.sh")
    for path in sorted(TESTS.glob("*.test")):
        lines = path.read_text().split("\n")

        def skipped(line):
            return line.strip(" \t")[:1] in ("", "#")
        i = 0
        while i < len(lines):
            if skipped(lines[i]):
                i += 1
                continue
            refused = lines[i].startswith("%%FAIL")
            i += refused
            line, body = i + 1, []
            while i < len(lines) and not (body and skipped(lines[i])):
                body.append(lines[i])
                i += 1
            if refused:
                yield Test(path.name, line, True, body[0], "null", body[1:])
            else:
                yield Test(path.name, line, False, body[0], body[1], body[2:])


def visible(data, most=400):
    """Bytes as one line of text, cut to `most` characters. A byte that isn't UTF-8 is `\\xff`."""
    def show(c):
        if c.isprintable():
            return c
        return {"\n": "\\n", "\r": "\\r", "\t": "\\t"}.get(c, f"\\u{ord(c):04x}" if c < "\U00010000" else f"\\U{ord(c):08x}")
    text = data.decode("utf-8", "backslashreplace")
    return "".join(map(show, text[:most])) + ("…" if len(text) > most else "")


def command_line(arguments, stdin):
    """A line for a shell that gives `stdin` to the command."""
    text = "".join(chr(b) if 0x20 <= b < 0x7F and chr(b) not in "'\\%" else {0x25: "%%", 0x0A: "\\n"}.get(b, f"\\{b:03o}")
                   for b in stdin)
    if not stdin and "-n" in arguments:
        return f"TZ=UTC {shlex.join(arguments)}"
    return f"printf -- '{text}' | TZ=UTC {shlex.join(arguments)}"
