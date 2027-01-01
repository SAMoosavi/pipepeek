# Pipepeek

**Build shell pipelines with a preview in your terminal.**

Pipe a log, a file, or another command into Pipepeek. It keeps the input so you
can try a filter, check the result, and add the next stage without starting the
producer again. When the pipeline is ready, quit to print it or save it as a script.

Pipepeek is written in [Blood](https://github.com/anomalyco/blood) and inspired by
[Ultimate Plumber (`up`)](https://github.com/akavel/up).

![Pipepeek demo: filter a log, complete a command, preview a pipe, and print the full pipeline](docs/demo.gif)

## Install

Linux x86-64 only. Installs to `~/.local/bin` and enables shell integration for your `$SHELL`:

```sh
curl -fsSL https://raw.githubusercontent.com/SAMoosavi/pipepeek/main/install.sh | bash
```

## Usage

Suppose `app.log` contains these lines:

```text
info worker started
error parser bad header
error parser missing field
error worker timed out
```

Start with the error lines:

```sh
cat app.log | grep '^error ' | ./pipepeek
```

Type `grep parser | cut -d" " -f3-` in the editor and press **Enter**:

```text
| grep parser | cut -d" " -f3-
Exit 0 | Preview: grep parser | cut -d" " -f3- | stdout + stderr
bad header
missing field
```

The line below the editor identifies which command produced the preview.
Typing a standalone `|` previews the stages to its left after a short pause.
Press **Tab** to complete a word or cycle through suggestions. **Enter** accepts
a highlighted suggestion; press it again to run the pipeline.

Press **Ctrl-O** to print the command and quit, or **Ctrl-X** to save it as an
executable script. Pipepeek also accepts files directly: `./pipepeek app.log`.

### Print the whole pipeline

Source the integration for your shell once per session, then start Pipepeek as
shown above.

| Shell | Command |
|---|---|
| Fish | `source ./shell/pipepeek.fish` |
| Bash | `source ./shell/pipepeek.bash` |
| Zsh | `source ./shell/pipepeek.zsh` |
| Nushell | `source ./shell/pipepeek.nu` |

Now quitting the example prints the full command to stdout:

```sh
cat app.log | grep '^error ' | grep parser | cut -d" " -f3-
```

In Nushell, use `^./pipepeek` to call the binary. See the
[usage guide](docs/usage.md#print-the-whole-pipeline) for shell-specific details.

### Keys to know

| Key | Action |
|---|---|
| Enter | Run the command and update the preview |
| Tab / Shift-Tab | Open completions or move through suggestions |
| Ctrl-P / Ctrl-N | Go back or forward through commands from this session |
| Up / Down, PgUp / PgDn | Scroll the preview |
| Ctrl-S / Ctrl-Q | Freeze streaming input so `sort` or `wc` sees EOF, then resume |
| Ctrl-O / Ctrl-C / Ctrl-D | Print the command and quit |
| Ctrl-X | Save a script, print the command, and quit |

Commands run with your permissions. Typing `|` can run the stages to its left,
and `--live` can run commands as you edit them.

## Build from source

Use [Blood 0.0.30](https://github.com/anomalyco/blood/releases/tag/v0.0.30)
and Clang 16+. Pipepeek has been tested on Linux x86-64 and needs a terminal
with `/dev/tty`.

```sh
blood build -o pipepeek
seq 100 | ./pipepeek -c 'grep 2 | wc -l'
```

Press Enter to see `19`. Run `./pipepeek --help` for options.

## Size and speed

In a local Linux x86-64 terminal benchmark, Pipepeek's stripped binary was
**298 KB** versus **3.14 MB** for `up`. The test measured the time from launch
to the visible result of `wc -l`:

| Input | Pipepeek | `up` |
|---|---:|---:|
| 1 MiB | 6.08 ms | 9.81 ms |
| 16 MiB | 18.10 ms | 21.84 ms |

See [the benchmark setup](docs/benchmarks.md) to reproduce the comparison.

## Project

The Blood package starts at [`package.blood`](package.blood). Implementation,
shell integrations, documentation, and terminal tests live in [`src/`](src/),
[`shell/`](shell/), [`docs/`](docs/), and [`tests/`](tests/).

```sh
blood check
blood lint
blood test
blood build -o pipepeek
python3 tests/terminal.py
```
