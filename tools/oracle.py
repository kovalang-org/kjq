"""What tools/conformance, tools/differential and tools/measure share: running programs under limits, jq's test files."""

import collections
import contextlib
import json
import os
import re
import resource
import select
import shlex
import shutil
import signal
import subprocess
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

NOTES = ROOT / "kova-out/running"  # what each worker runs, by the worker's process ID
SETTLED = .2  # seconds after which a note is worth writing through to the disk
case = ""  # a tool sets this to its seed, for the note
_guarded = 0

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


def _end(pid):
    """Kill a program and what it started (tools/torture runs some under `time`)."""
    listing = subprocess.run(["ps", "-axo", "pid=,ppid="], stdout=subprocess.PIPE, text=True).stdout
    for child in [int(line.split()[0]) for line in listing.splitlines() if line.split()[1] == str(pid)] + [pid]:
        with contextlib.suppress(ProcessLookupError):
            os.kill(child, signal.SIGKILL)


def _guard(source, note):
    """What outlives a worker: ends its program when the worker is gone or doesn't end it in time, and keeps in the file
    `note` what is running. The note stays if that was cut short, also by a crash of the machine."""
    for number in signal.SIGINT, signal.SIGTERM, signal.SIGHUP:
        signal.signal(number, signal.SIG_IGN)
    file = os.open(note, os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    pid, wait, rest = 0, None, b""
    while True:
        if not select.select([source], [], [], wait)[0]:
            if wait == SETTLED:  # it takes long enough to be worth finding again
                os.fsync(file)
                wait = left
            else:
                _end(pid)
                wait = None
            continue
        data = os.read(source, 1 << 16)
        if not data:
            break
        *lines, rest = (rest + data).split(b"\n")
        if lines:
            pid, left, what = json.loads(lines[-1])
            wait = SETTLED if pid else None
            os.ftruncate(file, 0)
            os.pwrite(file, what.encode("utf-8", "backslashreplace"), 0)
    if pid:
        _end(pid)
    else:
        os.unlink(note)


def _tell(pid, seconds, what=""):
    if _guarded == os.getpid():
        os.write(_guard_pipe, json.dumps((pid, seconds, what[:3000])).encode() + b"\n")


def start_worker():
    """Once in each process that calls `run`, before it: a program that crashes leaves no core, the soft limits that
    `run` sets for a moment do nothing to this process, and no program outlives it."""
    global _guard_pipe, _guarded
    NOTES.mkdir(parents=True, exist_ok=True)
    source, _guard_pipe = os.pipe()
    _guarded = os.getpid()
    if os.fork() == 0:
        try:
            os.dup2(source, 3)
            os.closerange(4, os.sysconf("SC_OPEN_MAX") if os.sysconf("SC_OPEN_MAX") < 1 << 16 else 1 << 16)
            _guard(3, NOTES / f"{Path(sys.argv[0]).name}.{_guarded}")
        finally:
            os._exit(0)
    os.close(source)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, _ring)
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.SIG_DFL)


def _limit(which, soft):
    old = resource.getrlimit(which)
    hard = old[1]
    if which == resource.RLIMIT_AS and sys.platform == "darwin":  # it takes the limit or not, but never keeps to it
        if os.environ.get("CAPPED") != "1":
            raise RuntimeError("this system can't limit a program's memory, and a random program may take all of it: "
                               "run this under tools/capped")
    else:
        resource.setrlimit(which, (soft if hard == resource.RLIM_INFINITY else min(soft, hard), hard))
    return which, old


def run(arguments, stdin, seconds, memory=4 << 30, output=1 << 20, *, merged=False):
    """Run a program on the bytes or open file `stdin`, with at most `seconds` (whole) of processor time and `memory` and `output`
    bytes. Its name in front of its messages becomes `jq`.

    posix_spawn starts a program in a fraction of the time subprocess takes with a preexec_fn, and a random comparison
    does little else. The child inherits this process's soft limits, so they are set around the call.
    """
    source = tempfile.TemporaryFile() if isinstance(stdin, bytes) else contextlib.nullcontext(stdin)
    with source as feed, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        if isinstance(stdin, bytes):
            feed.write(stdin)
            feed.seek(0)
        actions = [(os.POSIX_SPAWN_DUP2, file.fileno(), i) for i, file in enumerate((feed, out, out if merged else err))]
        limits = [_limit(resource.RLIMIT_AS, memory), _limit(resource.RLIMIT_CPU, seconds),
                  _limit(resource.RLIMIT_FSIZE, output)]
        try:
            pid = os.posix_spawn(arguments[0], arguments, ENVIRONMENT, file_actions=actions,
                                 setsigdef=[signal.SIGXCPU, signal.SIGXFSZ, signal.SIGPIPE])
        finally:
            for which, old in reversed(limits):
                resource.setrlimit(which, old)
        failure = None
        _tell(pid, seconds * 20 + 5, f"{case} {shlex.join(arguments)}")
        try:
            signal.setitimer(signal.ITIMER_REAL, seconds * 20)  # for one that waits; a busy machine needs the room
            _, status = os.waitpid(pid, 0)
            signal.setitimer(signal.ITIMER_REAL, 0)
        except _Alarm:
            _end(pid)
            _, status = os.waitpid(pid, 0)
            failure = "slow"
        _tell(0, 0)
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
        channel = 0 if merged else 1
        texts[channel] = _rename(arguments[0], texts[channel])
        return Result(code, *texts, failure)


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
