# Source in interactive Zsh to include the upstream command in Pipepeek's output.
[[ -o interactive ]] || return 0

_pipepeek_zsh_preexec() {
    emulate -L zsh -o extendedglob
    local stage='[[:space:]]#([^[:space:]|]#/)#pipepeek([[:space:]]*|)'
    if [[ $1 == ${~stage} || $1 == *\|${~stage} ]]; then
        export PIPEPEEK_HOST_LINE=$1
        export PIPEPEEK_HOST_SHELL=$(whence -p zsh)
    fi
}

_pipepeek_zsh_precmd() {
    unset PIPEPEEK_HOST_LINE PIPEPEEK_HOST_SHELL
}

typeset -gaU preexec_functions precmd_functions
preexec_functions+=(_pipepeek_zsh_preexec)
precmd_functions+=(_pipepeek_zsh_precmd)
