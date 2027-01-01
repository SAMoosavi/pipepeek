# Benchmarks

Build [`up` at `840f23c`](https://github.com/akavel/up/tree/840f23c) with
`go build -ldflags='-s -w' -o up .` in its checkout. From the Pipepeek root:

```sh
blood build -o pipepeek
python3 tests/terminal.py /path/to/up
```

The Python 3.11+ harness rotates program order each round. It uses an 80×24
pseudo-terminal, `/bin/sh`, and a temporary file of repeated eight-byte lines
as stdin. It times launch through the first visible input row, sends Enter for
the prefilled `wc -l`, then waits for the correct count. Each median excludes
one warm-up and uses 20 runs. Times include process startup and harness overhead.

These measurements use Linux x86-64, Blood 0.0.30 and Go 1.27.4.
Both binaries were stripped and dynamically linked. The Pipepeek
build used a `BLOOD_CC` wrapper invoking `clang -fno-vectorize "$@"` to avoid
a known Clang 23.1.5 loop-vectorization bug.

| Program | Bytes | 1 MiB launch to count | 16 MiB launch to count |
|---|---:|---:|---:|
| Pipepeek 0.1.0 | 298,448 | 6.077 ms | 18.096 ms |
| up `840f23c` | 3,137,799 | 9.810 ms | 21.841 ms |

These timings cover startup and one command, not scrolling or repeat commands.
