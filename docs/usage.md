# Using Pipepeek

Build a shell pipeline against the same input again and again. Type a command,
press Enter, and scroll through its output. Clear the command and press Enter
to see the original data.

See the [README](../README.md) for build instructions. To put `pipepeek` on
your PATH, copy the binary into a directory on your PATH.

When you quit, Pipepeek prints the current editor command to stdout. It prints
nothing if there is no command to return.

The preview header shows what you're looking at: captured input, a running
command, the result of a pipe prefix, or a result from before your latest edit.
When the terminal has room, the footer says whether quitting returns the full
pipeline or only the filter.

```sh
pipepeek access.log                    # open a file directly
git log --oneline | pipepeek           # read stdin
pipepeek                               # start with empty input
tail -f access.log | pipepeek -c 'sort | uniq -c'
cmd=$(seq 100 | pipepeek)              # quitting returns just the command
pipepeek --noinput -e bash -e=-c       # choose the runner
```

## Print the whole pipeline

Load the integration once per shell session from the project directory:

| Shell | Load the integration |
|---|---|
| Fish | `source ./shell/pipepeek.fish` |
| Bash | `source ./shell/pipepeek.bash` |
| Zsh | `source ./shell/pipepeek.zsh` |
| Nushell | `source ./shell/pipepeek.nu` |

Bash needs the command to be in interactive history. Its integration leaves
existing DEBUG traps alone. For example, start `cat a.log | grep error | ./pipepeek`,
edit `grep parser | cut -d" " -f 2`, and quit. Stdout receives:

```sh
cat a.log | grep error | grep parser | cut -d" " -f 2
```

In Nushell, use `^./pipepeek` to explicitly call the external binary:

```nu
echo 'parser info' | ^./pipepeek -c 'lines | first | str uppercase'
```

The integrations capture the upstream command when Pipepeek is the last stage
of a plain `|` pipeline. Preview runs only the editor contents on captured
stdin.
In another shell or a script, pass the input command explicitly:

```sh
cat a.log | grep error | ./pipepeek --source-pipeline 'cat a.log | grep error'
```

Ctrl-X still saves the editor command as a reusable filter.

| Key | Action |
|---|---|
| Enter | Run the editor contents, replacing any active preview |
| `\|` | Preview the pipeline to the left of the new pipe while keeping it in the editor |
| Tab / Shift-Tab | Open completions or move to the next / previous suggestion |
| Enter / Esc with suggestions open | Insert the selected suggestion / dismiss suggestions |
| Ctrl-P / Ctrl-N | Previous / next command in this session |
| Ctrl-O / Ctrl-C / Ctrl-D | Print the command to stdout and quit without saving |
| Ctrl-X | Save an executable `pipepeek1.sh`, `pipepeek2.sh`, etc., print the command, and quit |
| Up / Down, PgUp / PgDn | Scroll by line or page |
| Ctrl or Alt + Left / Right, Ctrl-Home | Pan the output or reset the view |
| Ctrl-S / Ctrl-Q | Freeze input and send EOF / resume and rerun the last submitted command |
| Home / End, Ctrl-A / Ctrl-E | Move to start / end |
| Left / Right, Ctrl-B / Ctrl-F | Move by character |
| Backspace / Delete | Delete before / after the cursor |
| Ctrl-U / Ctrl-K / Ctrl-W, Ctrl-Y | Cut left / right / previous word, paste the cut text |

Use Ctrl-S on a stream when `sort` or `wc` needs an end of input. The producer
can block while frozen. Ctrl-Q **repeats** the command, including side effects.
Input and merged stdout/stderr are each limited to 40 MiB by default.
`--buf 128` raises each limit to 128 MiB. Storage grows as data arrives.
Excess input is ignored; excess output stops the preview process group.
Control characters are sanitized for display. Bracketed paste flattens line breaks.

**Commands have your permissions.** The default runner is `$SHELL -c`, falling
back to `/bin/bash` or `/bin/sh`. The Zsh and Nushell integrations select the
active shell unless `-e` overrides it. Pipepeek adds `--stdin` to the default
Nushell runner so Nu can consume the captured input. To select it explicitly,
use `-e nu -e=--stdin -e=-c`. `-c` prefills the editor. `--live` runs
after 300 ms of inactivity, `--live=500` after 500 ms, and
`--unsafe-full-throttle` immediately after edits. These modes also run a
prefilled command. A delay cannot make unfinished commands safe.

Typing a standalone `|` previews the pipeline to its left after a short pause,
even with live mode off. The editor keeps the `|` so you can add the next stage.
Quoted or pasted pipes do not trigger this shortcut. A second operator typed
within the pause turns it into `||` or `|&` without running a pipe preview.

Tab uses the shell that runs your pipeline (`$SHELL` or `-e`). Fish offers its
own suggestions, including options supplied by Fish completion definitions.
Bash uses `compgen` for commands and paths. `sh`, Dash, Zsh, Ksh, and Ash
offer a basic PATH and filename fallback. Nushell completes its built-in command
names and paths, quoting filenames with spaces. A unique match is inserted immediately.
Multiple matches appear on one line below the command and above the preview.
Tab cycles through them; Enter inserts the highlighted choice. Spaces in completed
paths are escaped. Words inside quotes and Bash/Zsh prompt plugins are not
supported. After inserting a suggestion, press Enter again to run the pipeline.
In `--live` mode, a completed insertion follows the configured delay. Browsing
the list does not run anything.

`-o FILE` selects a new script path; `-o -` makes Ctrl-X print the command.
Existing files are never overwritten. On save failure the editor stays open.
Use `--no-colors` or `NO_COLOR` for plain text and `--help` for all options.
`--debug` creates `pipepeek.debug` with input sizes and freeze state.

## What changed from up

Based on a review of [akavel/up at 840f23c](https://github.com/akavel/up/tree/840f23c)
and its [issues and pull requests](https://github.com/akavel/up/issues?q=is%3Aissue).
Pipepeek keeps the interactive workflow and the
main long options, with different save names, diagnostics and overwrite behavior.

- [#64](https://github.com/akavel/up/issues/64) and [PR #65](https://github.com/akavel/up/pull/65): session history and direct command output.
- [#58](https://github.com/akavel/up/issues/58), [#51](https://github.com/akavel/up/issues/51) and [#37](https://github.com/akavel/up/issues/37): scrolling command line, wide character widths and bracketed paste.
- [#7](https://github.com/akavel/up/issues/7), [#50](https://github.com/akavel/up/issues/50): direct file and empty-input startup.
- [#39](https://github.com/akavel/up/issues/39), [PR #41](https://github.com/akavel/up/pull/41) and [#8](https://github.com/akavel/up/issues/8): optional delayed execution and visible LIVE status.

For Bubblewrap isolation, persistent bookmarks or snippets, see
[Pipr](https://github.com/elkowar/pipr). Pipepeek does not sandbox commands,
parse shell stages or retain history on disk.

