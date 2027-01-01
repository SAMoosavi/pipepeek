function __pipepeek_capture_source --on-event fish_preexec
    set -e PIPEPEEK_FISH_SOURCE
    set -l line "$argv[1]"
    set -l process (commandline --input="$line" --current-process | string collect)
    if not string match -rq '^\s*(?:\S*/)?pipepeek(?:\s|$)' -- "$process"
        return
    end
    set -l job (commandline --input="$line" --current-job | string collect)
    set -l length (math (string length -- "$job") - (string length -- "$process"))
    if test "$length" -gt 0
        set -l prefix (string sub -l "$length" -- "$job" | string collect)
        set -l upstream (string match -rg '(?s)^(.+?)(?<![&>])\|\s*$' -- "$prefix" | string trim | string collect)
        if test -n "$upstream"
            set -gx PIPEPEEK_FISH_SOURCE "$upstream"
        end
    end
end

function __pipepeek_clear_source --on-event fish_postexec
    set -e PIPEPEEK_FISH_SOURCE
end

set -l pipepeek_root (path resolve (path dirname (status filename))/..)
function pipepeek --description 'Edit and print a full shell pipeline' --inherit-variable pipepeek_root
    set -l executable (command -s pipepeek)
    if not set -q executable[1]
        set executable "$pipepeek_root/pipepeek"
    end
    command "$executable" $argv
end
