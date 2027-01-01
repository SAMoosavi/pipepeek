# Pipepeek terminal UI improvement plan

The command editor already has a useful workflow: type a stage, inspect the
output, and keep editing. The main problem is that the screen makes three
different things look alike: captured input, output from an earlier command,
and output from the draft currently on screen. Fix that before changing colors
or adding more controls.

## What the review found before the redesign

| Priority | Problem | Where it comes from |
|---|---|---|
| High | `printf before \|` and the unrun draft `printf before \| cat` showed the same `edited  exit 0` footer. The result did not say it came from the prefix. Running `true` produced a blank preview. | [`main.blood`](../src/main.blood), [`display.blood`](../src/display.blood) |
| High | At 15 columns, the footer was clipped to `edited  Tab nex`. At one row, Enter could insert a selection from a chooser the user couldn't see. | [`display.blood`](../src/display.blood) |
| High | Completion insertion bypassed the normal edit scheduler. A unique completion could leave live output stale, and an edit could leave the old pipe prefix queued. | [`main.blood`](../src/main.blood) |
| Medium | Launch, completion, and save feedback shared one message slot. A launch failure showed the original input below the failed draft. Stdout and stderr shared the same unlabelled output. | [`main.blood`](../src/main.blood), [`process.blood`](../src/process.blood) |
| Medium | The TUI didn't say whether exit printed the entire pipeline or just the filter. Ctrl-X saved the filter even when stdout received the full pipeline. | [`main.blood`](../src/main.blood) |

## Proposed screen and keys

Let the command and caret lead. Use the terminal's colors, with text labels and
brackets that still work under `NO_COLOR`. Keep the requested completion row
directly below the command, between thin rules when they fit. Put preview
provenance next to the preview, rather than burying it in the footer.

Example with a draft changed after a prefix preview:

```text
> grep error | grep parser
────────────────────────────────────────────────────────
  [parser.log]  parser-old.log                     1 of 2
────────────────────────────────────────────────────────
Prefix preview: grep error                         exit 0
error parser bad header
error worker timed out
Tab next  Shift-Tab previous  Enter insert  Esc dismiss
```

Without a chooser, the preview takes those rows back and the footer shows the
few keys that matter in that state. Useful preview labels include `Input`,
`Waiting for input`, `Running`, `Prefix preview`, `Previous result`, `No output`,
`Exit 7`, and `Output capped`. Show `Full pipeline on exit` or `Filter only` when
there is room. On a very small terminal, the chooser gets priority over preview
lines, but an invisible chooser must never change what Enter does.

- Tab opens completions or selects the next match; Shift-Tab selects the previous
  one. Keep single-match insertion. Enter accepts a highlighted match, then the
  next Enter runs the draft. Esc dismisses suggestions without editing.
- Enter outside the chooser runs the draft. A blank draft returns to captured
  input. Typing a standalone outer `|` still previews the prefix.
- Keep the current history, scroll, freeze/resume, and exit keys. In the footer,
  call Ctrl-O `Print & quit`. Ctrl-C and Ctrl-D remain aliases; Ctrl-X still saves
  the filter as a script.

## Implementation order

1. **Fix state and scheduling.** In `src/main.blood`, separate the editable draft,
   pending run, and displayed result. Store the displayed command, how it ran
   (Enter, live, prefix, or resume), and its outcome together. Route typing,
   history recall, and completion insertion through one draft-change path.
   Revalidate a pending prefix after every draft change. With `--live`, start
   the configured delay after an insertion is committed and the chooser is closed;
   browsing or dismissing choices must never submit a run. Keep child process
   spawning and cleanup in `src/process.blood`.
2. **Fix layout and feedback.** In `src/display.blood`, compute available rows
   once for both drawing and page scrolling. Prioritize current state over
   secondary key hints. Add a visible cue for clipped commands, keep the
   selected match visible, and distinguish an empty successful result from
   waiting or failure. Start by labelling the existing merged stdout/stderr
   stream rather than changing how output is captured.
3. **Make exit behavior visible and verify it.** Resolve upstream context once,
   before entering the TUI, and use the same context in the display and exit
   path. Extend the existing pseudo-terminal suite to assert the latest frame
   and cursor position instead of finding text anywhere in accumulated output.
   Retain shell-specific completion and full-pipeline tests.

## Acceptance checks

- A pipe-prefix result stays labelled `Prefix preview` while the next stage is
  being edited. An invalidated prefix never runs. Accepting a selection in
  manual mode requires a second Enter to run it.
- At 80×24, 40×8, 15×6, and heights 1 through 5, the frame and caret stay in
  bounds. Resize with suggestions open. Check wide characters, combining
  marks, long paths, and `NO_COLOR`. Confirm PgUp/PgDn use the actual preview
  height.
- Empty output, running, failure, stale output, and capped output are
  distinguishable when a status row fits. Save failure keeps the draft open.
- Fish, Bash, Zsh, and Nushell still preview, complete, and print the full
  pipeline. An explicit `--source-pipeline` takes precedence. Redirected stdout
  contains only the returned command, with no terminal control bytes.
- Re-run the [size and speed comparison](benchmarks.md) against a saved baseline.
  The audit build measured **298,448 bytes**; local launch-to-count medians were
  **4.86 ms at 1 MiB** and **15.44 ms at 16 MiB**. Compare old and new builds
  interleaved on the same machine. The first redesign can use the existing
  Blood renderer and test harness without adding a runtime dependency.

## Redesign verification

The [terminal suite](../tests/terminal.py) passed with Fish, Bash, Zsh, and
Nushell available. It checks preview identity, live completion, chooser
resizing and paging, and clean stdout on exit.

In a fresh interleaved comparison (20 runs per build after warm-up):

| Build | Bytes | 1 MiB launch to count | 16 MiB launch to count |
|---|---:|---:|---:|
| Before redesign | 299,472 | 4.735 ms | 14.640 ms |
| After redesign | 300,368 | 4.933 ms | 15.199 ms |
