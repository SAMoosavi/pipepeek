# Source this in interactive Bash to pass the current command line to Pipepeek.
if [[ $- != *i* ]]; then
    return
fi

__pipepeek_bash_capture() {
    unset PIPEPEEK_BASH_LINE
    case ${1%%[[:space:]]*} in
        pipepeek|*/pipepeek) ;;
        *) return 0 ;;
    esac
    local entry number
    entry=$(HISTTIMEFORMAT= builtin history 1)
    entry=${entry#"${entry%%[![:blank:]]*}"}
    number=${entry%%[[:blank:]]*}
    if [[ $number == "$HISTCMD" && $number != "$__pipepeek_bash_previous" ]]; then
        export PIPEPEEK_BASH_LINE=${entry#"$number  "}
    fi
    return 0
}

__pipepeek_bash_prompt() {
    if [[ -z ${__pipepeek_bash_state-} ]]; then
        # Bash hides the caller's DEBUG trap while a file is being sourced.
        if [[ -n $(trap -p DEBUG) ]]; then
            printf '%s\n' 'Pipepeek: Bash already has a DEBUG trap; use --source-pipeline to pass the upstream command.' >&2
            __pipepeek_bash_state=blocked
        else
            trap '__pipepeek_bash_capture "$BASH_COMMAND"' DEBUG
            __pipepeek_bash_state=active
        fi
    fi
    [[ $__pipepeek_bash_state == active ]] || return 0
    unset PIPEPEEK_BASH_LINE
    local entry
    entry=$(HISTTIMEFORMAT= builtin history 1)
    entry=${entry#"${entry%%[![:blank:]]*}"}
    __pipepeek_bash_previous=${entry%%[[:blank:]]*}
}
declare -ft __pipepeek_bash_prompt

if [[ -z ${__pipepeek_bash_hook_added-} ]]; then
    PROMPT_COMMAND+=(__pipepeek_bash_prompt)
    __pipepeek_bash_hook_added=1
fi
