"""Set PIPEPEEK to choose the test binary; pass comparison binaries as arguments."""
import os
import pty
import re
import select
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
import termios
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path

APP = Path(os.environ.get("PIPEPEEK", "./pipepeek")).resolve()
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
FRAME_START = b"\x1b[?25l\x1b[H\x1b[J"
CURSOR = re.compile(rb"\x1b\[(\d+);(\d+)H")


def latest_frame(data):
    end = data.rfind(b"\x1b[?25h")
    start = data.rfind(FRAME_START, 0, end)
    if start < 0:
        return None
    parts = CURSOR.split(data[start + len(FRAME_START):end])
    rows = {1: CSI.sub(b"", parts[0])}
    cursor = (1, 1)
    for row, col, text in zip(parts[1::3], parts[2::3], parts[3::3]):
        cursor = (int(row), int(col))
        if text:
            rows[cursor[0]] = CSI.sub(b"", text)
    return rows, cursor


@contextmanager
def session(program, source, *args, stdout=None, shell="/bin/sh", term="xterm-256color",
            size=(24, 80), with_terminal=False):
    pid, tty = pty.fork()
    if not pid:
        termios.tcsetwinsize(0, size)
        os.dup2(source, 0)
        if stdout is not None:
            os.dup2(stdout, 1)
        os.environ.update(TERM=term, SHELL=shell)
        os.execv(program, [program, *args])

    def expect(word=None, raw=False, frame=None):
        deadline = time.monotonic() + 4
        data = b""
        while select.select([tty], [], [], max(0, deadline - time.monotonic()))[0]:
            try:
                data += os.read(tty, 65536)
            except OSError:
                if word is None and frame is None:
                    return
                break
            if frame is not None:
                latest = latest_frame(data)
                if latest is not None and frame(*latest):
                    return latest
            elif word is not None and word in (data if raw else CSI.sub(b"", data)):
                return
            if time.monotonic() >= deadline:
                break
        raise AssertionError((word, data[-400:]))

    try:
        send = lambda text: os.write(tty, text)
        yield (send, expect, tty) if with_terminal else (send, expect)
    finally:
        os.close(tty)
        os.waitpid(pid, 0)


def smoke():
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as f:
        path = Path(tmp, "run.sh")
        f.write("吃饭\n喝茶\n".encode())
        f.seek(0)
        with session(APP, f.fileno(), "-o", str(path)) as (send, expect):
            expect("喝茶".encode())
            send(b"wc -l\r")
            expect(b"Exit 0")
            send(b"\x15echo error >&2; exit 7\r")
            expect(b"Exit 7")
            send(b"\x10\x10\x18")
            expect(b"Saved")
        assert path.read_text().endswith("'wc -l'\n")
        assert subprocess.check_output([path], input=b"hello\nworld\n").strip() == b"2"
        with session(APP, f.fileno(), "-o", str(path), "-c", "echo ok") as (send, expect):
            expect(b"Enter run")
            send(b"\x18")
            expect(b"Save failed")
            send(b"\x0f")
            expect(b"echo ok")
        assert path.read_text().endswith("'wc -l'\n")
        with tempfile.TemporaryFile() as output:
            with session(APP, f.fileno(), "--noinput", stdout=output.fileno()) as (send, expect):
                expect(b"Enter run")
                send(b"sleep 60\r")
                expect(b"Running")
                send(b"\x15printf 'result: %s' $((10+3))\r")
                expect(b"result: 13")
                send(b"\x0f")
                expect(None)
            output.seek(0)
            assert output.read() == b"printf 'result: %s' $((10+3))\n"
        with session(APP, f.fileno(), "--live=20") as (send, expect):
            expect(b"LIVE")
            send(b"echo $((50+7))")
            expect(b"57")
            send(b"\x03")
    r, w = os.pipe()
    try:
        os.write(w, b"one\n")
        with session(APP, r) as (send, expect):
            expect(b"one")
            send(b"wc -l\r")
            expect(b"Running")
            send(b"\x13")
            expect(b"Exit 0")
            os.write(w, b"two\n")
            send(b"\x11")
            expect(b"Running")
            send(b"\x13")
            expect(frame=lambda rows, _: rows.get(3) == b"2")
            send(b"\x03")
    finally:
        os.close(r)
        os.close(w)
    with tempfile.TemporaryFile() as f:
        f.write(b"start\n" + b"x" * (1024 * 1024))
        f.seek(0)
        with session(APP, f.fileno(), "--buf=1", "-e", "/bin/sh", "-e=-c") as (send, expect):
            expect(b"Input capped")
            send(b"wc -c\r")
            expect(b"1048576")
            send(b"\x15yes abc\r")
            expect(b"Output capped")
            send(b"\x03")
            expect(None)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp, "input")
        source.write_bytes(b"one\ntwo\n")
        with session(APP, 0, str(source)) as (send, expect):
            expect(b"two")
            send(b"\x1b[200~printf\r'paste-%s' 42\x1b[201~")
            expect(b"| printf 'paste-%s' 42")
            send(b"\r")
            expect(b"paste-42")
            send(b"\x03")
            expect(None)
    with tempfile.TemporaryFile() as source:
        source.write(b"original input\n")
        source.seek(0)
        with session(APP, source.fileno(), "-e", "/missing-pipepeek-runner", "-c", "echo fail") as (send, expect):
            expect(frame=lambda rows, _: rows.get(3) == b"original input")
            send(b"\r")
            expect(frame=lambda rows, _: rows.get(2, b"").startswith(b"Launch failed") and 3 not in rows)
            send(b"\x03")
            expect(None)
    print("Terminal smoke tests passed")


def completion():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp, "space name.txt")
        target.touch()
        for shell in ("fish", "bash", "sh", "zsh"):
            runner = shutil.which(shell)
            if runner is None:
                continue
            with tempfile.TemporaryFile() as output:
                args = ["-e", runner, "-e=-c", "--noinput", "-c", f"cat {tmp}/spa"]
                with session(APP, 0, *args, stdout=output.fileno()) as (send, expect):
                    expect(b"Tab complete")
                    send(b"\t")
                    expect(b"space\\ name.txt")
                    send(b"\x0f")
                    expect(None)
                output.seek(0)
                assert output.read() == f"cat {tmp}/space\\ name.txt \n".encode(), shell
        if shutil.which("fish"):
            with tempfile.TemporaryFile() as output:
                args = ["--noinput", "-c", "string collect --no-n"]
                with session(APP, 0, *args, stdout=output.fileno(), shell=shutil.which("fish")) as (send, expect):
                    expect(b"Tab complete")
                    send(b"\t")
                    expect(b"--no-trim-newlines")
                    send(b"\x0f")
                    expect(None)
                output.seek(0)
                assert output.read() == b"string collect --no-trim-newlines \n"
    print("Shell completion tests passed")


def suggestion_row():
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as source:
        Path(tmp, "pick-a").write_text("result A\n")
        Path(tmp, "pick-b").write_text("result B\n")
        source.write(b"original preview\n")
        source.seek(0)
        command = f"cat {tmp}/pick".encode()
        with session(APP, source.fileno(), "--no-colors", "-c", command.decode()) as (send, expect):
            expect(frame=lambda rows, _: rows.get(3) == b"original preview")
            send(b"\t")
            divider = "─".encode() * 80
            expect(frame=lambda rows, _: rows.get(2) == rows.get(4) == divider
                   and rows[3].startswith(b"[pick-a]  pick-b") and rows[3].endswith(b"1/2")
                   and rows.get(6) == b"original preview")
            send(b"\t")
            expect(b"\x1b[3;1Hpick-a  [pick-b]", raw=True)
            send(b"\x1b[Z")
            expect(b"\x1b[3;1H[pick-a]  pick-b", raw=True)
            send(b"\x1b")
            expect(frame=lambda rows, _: rows.get(3) == b"original preview")
            send(b"\t")
            expect(b"\x1b[3;1H[pick-a]", raw=True)
            send(b"\t")
            expect(b"\x1b[3;1Hpick-a  [pick-b]", raw=True)
            send(b"\r")
            expect(frame=lambda rows, _: rows.get(1) == b"| " + command + b"-b "
                   and rows.get(3) == b"original preview")
            send(b"\r")
            expect(frame=lambda rows, _: rows.get(3) == b"result B" and b"Preview:" in rows[2])
            send(b"\x15true\r")
            expect(frame=lambda rows, _: rows[2].startswith(b"No output | Preview: true") and 3 not in rows)
            send(b"x")
            expect(frame=lambda rows, _: b"No output | Previous result: true" in rows[2])
            send(b"\x03")
            expect(None)
    print("Suggestion row and selection tests passed")


def compact_layout():
    def bounded(rows, cursor, height, width):
        def cells(text):
            return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
                       for c in text.decode())
        assert all(1 <= row <= height and cells(text) <= width for row, text in rows.items()), rows
        assert 1 <= cursor[0] <= height and 1 <= cursor[1] <= width, cursor

    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as data:
        directory = Path(tmp, "a-directory-with-a-deliberately-long-name")
        directory.mkdir()
        for name in ("pick-a", "pick-b"):
            (directory / name).touch()
        # One wide character and one combining mark exercise terminal cell width.
        data.write("01 界 e\u0301\n02\n03\n04\n05\n06\n07\n08\n09\n".encode())
        data.seek(0)
        cmd = f"cat {directory}/pick"
        with session(APP, data.fileno(), "--no-colors", "-c", cmd,
                     size=(8, 40), with_terminal=True) as (send, expect, tty):
            rows, cursor = expect(frame=lambda rows, _: 3 in rows)
            assert rows[1].startswith(b"| <"), rows
            bounded(rows, cursor, 8, 40)
            send(b"\t")
            expect(frame=lambda rows, _: b"[pick-a]" in rows.get(3, b""))
            for height in (6, 5, 4, 3, 2):
                termios.tcsetwinsize(tty, (height, 15))
                rows, cursor = expect(frame=lambda rows, _: b"[pick-a]" in rows.get(2, b"")
                                      and max(rows) <= height)
                bounded(rows, cursor, height, 15)
                if height == 6:
                    assert rows[5].startswith(b"01") and rows[6] == b"02", rows
                    send(b"\x1b[6~")
                    expect(frame=lambda rows, _: b"[pick-a]" in rows.get(2, b"") and rows.get(5) == b"03")
            termios.tcsetwinsize(tty, (1, 15))
            rows, cursor = expect(frame=lambda rows, _: set(rows) == {1})
            bounded(rows, cursor, 1, 15)
            send(b"\r")
            expect(frame=lambda rows, _: set(rows) == {1})
            termios.tcsetwinsize(tty, (6, 50))
            expect(frame=lambda rows, _: rows.get(2, b"").startswith(b"Exit 1 | Preview")
                   and rows[1].endswith(b"/pick"))
            send(b"\x03")
            expect(None)
    print("Compact layout and resize tests passed")


def live_completion():
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "unique.txt").write_text("live completion ran\n")
        with session(APP, 0, "--noinput", "--live=500", "-c", f"cat {tmp}/uniq") as (send, expect):
            expect(b"Tab complete")
            send(b"\t")
            expect(frame=lambda rows, _: rows[1].endswith(b"unique.txt "))
            expect(frame=lambda rows, _: rows.get(3) == b"live completion ran")
            send(b"\x03")
            expect(None)
    print("Live completion scheduling passed")


def pipe_preview():
    with tempfile.TemporaryDirectory() as tmp:
        marker = Path(tmp, "ran")
        with session(APP, 0, "--noinput") as (send, expect):
            expect(b"Tab complete")
            send(b"printf 'apple\\npear\\n' |")
            expect(frame=lambda rows, _: b"Prefix preview" in rows.get(2, b"") and rows.get(3) == b"apple")
            send(b" wc -l")
            expect(frame=lambda rows, _: b"wc -l" in rows[1] and b"Prefix preview" in rows[2]
                   and rows.get(3) == b"apple")
            send(b"\r")
            expect(frame=lambda rows, _: rows.get(3) == b"2")
            cmd = f"touch {marker} |".encode()
            send(b"\x15" + cmd)
            send(b"|")
            expect(cmd + b"|")
            time.sleep(0.25)
            assert not marker.exists()
            send(b"\x15\x1b[200~" + cmd + b"\x1b[201~")
            expect(cmd)
            time.sleep(0.25)
            assert not marker.exists()
            send(b"\x03")
            expect(None)
    print("Automatic pipe preview tests passed")


def print_on_exit():
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp, "command.sh")
        for key in (b"\x03", b"\x04", b"\x0f", b"\x18"):
            with tempfile.TemporaryFile() as output:
                with session(APP, 0, "--noinput", "-o", str(script), stdout=output.fileno()) as (send, expect):
                    expect(b"Tab complete")
                    send(b"printf 'current command'")
                    expect(b"| printf 'current command'")
                    send(key)
                    expect(None)
                output.seek(0)
                assert output.read() == b"printf 'current command'\n", key
                assert script.exists() == (key == b"\x18")
        with tempfile.TemporaryFile() as output:
            with session(APP, 0, "--noinput", stdout=output.fileno()) as (send, expect):
                expect(b"Tab complete")
                send(b"\x03")
                expect(None)
            output.seek(0)
            assert output.read() == b""
    print("Print on exit tests passed")


def upstream_pipeline():
    with tempfile.TemporaryFile() as output:
        args = ["--noinput", "--source-pipeline", "cat a.log | grep error", "-c", "grep parser"]
        with session(APP, 0, *args, stdout=output.fileno()) as (send, expect):
            expect(b"Full pipeline")
            send(b"\x03")
            expect(None)
        output.seek(0)
        assert output.read() == b"cat a.log | grep error | grep parser\n"
    fish = shutil.which("fish")
    if fish is None:
        return
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        (directory / "pipepeek").symlink_to(APP)
        source = directory / "a.log"
        source.write_text("error parser\ninfo parser\n")
        script = Path(__file__).resolve().parents[1] / "shell" / "pipepeek.fish"
        setup = (f"cd {shlex.quote(tmp)}; set -gx PATH {shlex.quote(tmp)} $PATH; source {shlex.quote(str(script))}; "
                 "function fish_prompt; printf 'PIPEPEEK-TEST> '; end")
        with session(fish, 0, "--no-config", "--private", "-C", setup, shell=fish, term="dumb") as (send, expect):
            expect(b"PIPEPEEK-TEST> ")
            upstream = f"cat {shlex.quote(str(source))} | grep error"
            edit = 'grep parser | cut -d" " -f 2'
            for executable in ("pipepeek", "./pipepeek"):
                send(f"true; {upstream} | {executable} -c '{edit}'\n".encode())
                expect(b"\x1b[?1049h", raw=True)
                send(b"\x04")
                expect(b"\x1b[?1049l" + f"{upstream} | {edit}\r\n".encode(), raw=True)
            send(b"./pipepeek -c 'echo standalone'\n")
            expect(b"\x1b[?1049h", raw=True)
            send(b"\x04")
            expect(b"\x1b[?1049l" + b"echo standalone\r\n", raw=True)
            send(b"exit\n")
            expect(None)
    print("Full pipeline output tests passed")


def bash_upstream_pipeline():
    bash = shutil.which("bash")
    if bash is None:
        return
    script = Path(__file__).resolve().parents[1] / "shell" / "pipepeek.bash"
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "pipepeek").symlink_to(APP)
        with session(bash, 0, "--noprofile", "--norc", "-i", shell=bash, term="dumb") as (send, expect):
            setup = (f"cd {shlex.quote(tmp)}; HISTFILE=/dev/null; HISTCONTROL=ignorespace; "
                     f"PS1='PIPEPEEK-BASH> '; source {shlex.quote(str(script))}\n")
            send(setup.encode())
            expect(b"\r\nPIPEPEEK-BASH> ", raw=True)
            edit = "grep parser | wc -l"
            upstream = "printf 'error|parser\\n' | grep error"
            for prefix, expected in (
                (f"true; {upstream} | ", f"{upstream} | {edit}"),
                (" printf 'ignore this history entry' | ", edit),
                ("", edit),
            ):
                send(f"{prefix}./pipepeek -c '{edit}'\n".encode())
                expect(b"\x1b[?1049h", raw=True)
                send(b"\x04")
                expect(b"\x1b[?1049l" + f"{expected}\r\n".encode(), raw=True)
            send(b"exit\n")
            expect(None)
        with session(bash, 0, "--noprofile", "--norc", "-i", shell=bash, term="dumb") as (send, expect):
            send(("HISTFILE=/dev/null; trap ': PREEXISTING' DEBUG; "
                  f"source {shlex.quote(str(script))}\n").encode())
            expect(b"Bash already has a DEBUG trap")
            send(b"trap -p DEBUG\n")
            expect(b"trap -- ': PREEXISTING' DEBUG\r\n", raw=True)
            send(b"exit\n")
            expect(None)
    print("Bash pipeline output tests passed")


def extra_shells():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        (directory / "pipepeek").symlink_to(APP)
        zsh = shutil.which("zsh")
        if zsh:
            script = shlex.quote(str(root / "shell" / "pipepeek.zsh"))
            with session(zsh, 0, "-f", "-i", term="dumb") as (send, expect):
                send(f"cd {shlex.quote(tmp)}; PROMPT='PIPEPEEK-ZSH> '; source {script}\n".encode())
                expect(b"PIPEPEEK-ZSH> ")
                send(b"""printf 'example\\n' | ./pipepeek -c 'read -r row; print -r -- "$row-zsh"'\n""")
                expect(b"\x1b[?1049h", raw=True)
                send(b"\r")
                expect(b"\x1b[3;1Hexample-zsh", raw=True)
                send(b"\x04")
                expect(b"""\x1b[?1049lprintf 'example\\n' | read -r row; print -r -- "$row-zsh"\r\n""", raw=True)
                send(b"exit\n")
                expect(None)
            print("Zsh pipeline tests passed")
        nu = shutil.which("nu")
        if nu:
            source = directory / "space name.txt"
            source.touch()
            with tempfile.TemporaryFile() as out:
                args = ["--noinput", "-c", f"open {tmp}/spa"]
                with session(APP, 0, *args, stdout=out.fileno(), shell=nu) as (send, expect):
                    expect(b"Tab complete")
                    send(b"\t")
                    expect(f'"{source}"'.encode())
                    send(b"\x04")
                    expect(None)
                out.seek(0)
                assert out.read() == f'open "{source}" \n'.encode()
            with tempfile.TemporaryFile() as out:
                with session(APP, 0, "--noinput", "-c", "wher", stdout=out.fileno(), shell=nu) as (send, expect):
                    expect(b"Tab complete")
                    send(b"\t")
                    expect(b"| where ")
                    send(b"\x04")
                    expect(None)
                out.seek(0)
                assert out.read() == b"where \n"
            script = root / "shell" / "pipepeek.nu"
            setup = (f'cd "{tmp}"; source "{script}"; $env.PROMPT_COMMAND = {{|| "PIPEPEEK-NU> " }}; '
                     '$env.PROMPT_INDICATOR = ""')
            with session(nu, 0, "--no-config-file", "--no-history", "--execute", setup, term="dumb") as (send, expect):
                expect(b"PIPEPEEK-NU> ")
                send(b"echo 'example' | ^./pipepeek -c 'lines | first | str uppercase'\r")
                expect(b"\x1b[?1049h", raw=True)
                send(b"\r")
                expect(b"\x1b[3;1HEXAMPLE", raw=True)
                send(b"\x04")
                expect(b"\x1b[?1049lecho 'example' | lines | first | str uppercase\r\n", raw=True)
                send(b"exit\r")
                expect(None)
            print("Nushell completion and pipeline tests passed")


def bench(programs, mib):
    timings = {p: [] for p in programs}
    lines = 131072 * mib
    expected = str(lines).encode()
    with tempfile.TemporaryFile() as f:
        f.write(b"marker!\n" * lines)
        for i in range(21):
            offset = i % len(programs)
            for program in programs[offset:] + programs[:offset]:
                f.seek(0)
                start = time.perf_counter_ns()
                with session(program, f.fileno(), "-c", "wc -l") as (send, expect):
                    expect(b"marker!")
                    shown = time.perf_counter_ns()
                    send(b"\r")
                    expect(expected)
                    end = time.perf_counter_ns()
                    send(b"\x03")
                    expect(None)
                timings[program].append(((shown-start)/1e6, (end-shown)/1e6, (end-start)/1e6))
    for program, runs in timings.items():
        print(mib, "MiB", program, program.stat().st_size, "bytes; median ms: first row, Enter to count, total",
              *[round(statistics.median(col), 3) for col in zip(*runs[1:])])


if __name__ == "__main__":
    for shell in ("fish", "bash", "zsh", "nu"):
        if shutil.which(shell) is None:
            print(f"SKIP shell-specific tests: {shell} is not installed")
    smoke()
    completion()
    suggestion_row()
    compact_layout()
    live_completion()
    pipe_preview()
    print_on_exit()
    upstream_pipeline()
    bash_upstream_pipeline()
    extra_shells()
    if len(sys.argv) > 1:
        programs = [APP, *(Path(path).resolve() for path in sys.argv[1:])]
        for mib in (1, 16):
            bench(programs, mib)
