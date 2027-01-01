# Source in interactive Nushell to include the upstream command in Pipepeek's output.
let capture = {||
    let line = (commandline)
    let pipepeek = ($line =~ '(^|\|)\s*\^?(?:[^\s|]*/)?pipepeek(?:\s|$)')
    $env.PIPEPEEK_HOST_LINE = if $pipepeek { $line } else { '' }
    $env.PIPEPEEK_HOST_SHELL = if $pipepeek { $nu.current-exe } else { '' }
}
let previous = ($env.config.hooks.pre_execution? | default [])
let hooks = if ($previous | describe | str starts-with 'list') { $previous } else { [$previous] }
$env.config.hooks.pre_execution = ($hooks | append $capture)
