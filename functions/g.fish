function g
    # No arguments → open interactive picker
    if test (count $argv) -eq 0
        __g_widget
        return $status
    end

    # Flags
    if test "$argv[1]" = "--help"
        _g_help
        return 0
    end

    if test "$argv[1]" = "--version"
        echo "g.fish 0.1.0"
        return 0
    end

    # Explicit delimiter `--`
    set -l dash_idx 0
    for i in (seq (count $argv))
        if test "$argv[$i]" = "--"
            set dash_idx $i
            break
        end
    end

    if test $dash_idx -gt 0
        set -l query (string join ' ' $argv[1..(math $dash_idx - 1)])
        set -l cmd $argv[(math $dash_idx + 1)..-1]
        _g_resolve $query 0 $cmd
        return $status
    end

    # Trailing `-` means cd-only (no command dispatch)
    if test "$argv[-1]" = "-"
        set -l query (string join ' ' $argv[1..-2])
        _g_resolve $query 1
        return $status
    end

    # Greedy heuristic: try the longest leading token sequence as directory query
    set -l n (count $argv)
    for i in (seq $n -1 1)
        set -l query (string join ' ' $argv[1..$i])
        set -l cmd $argv[(math $i + 1)..-1]

        set -l match_line (__g_query $query | head -n 1)
        if test -n "$match_line"
            _g_dispatch $match_line 0 $cmd
            return 0
        end
    end

    echo "g: no directory match found" >&2
    return 1
end

function _g_resolve
    set -l query $argv[1]
    set -l cd_only $argv[2]
    set -l cmd $argv[3..-1]

    set -l match_line (__g_query $query | head -n 1)
    if test -n "$match_line"
        _g_dispatch $match_line $cd_only $cmd
        return 0
    end

    echo "g: no directory match found" >&2
    return 1
end

function _g_dispatch
    set -l line $argv[1]
    set -l cd_only $argv[2]
    set -l cmd_tokens $argv[3..-1]

    set -l parts (string split '|' $line)
    set -l score $parts[1]
    set -l dir $parts[2]

    set -l c_dir (set_color $fish_color_cwd 2>/dev/null; or set_color cyan)
    set -l c_cmd (set_color $fish_color_command 2>/dev/null; or set_color green)
    set -l c_reset (set_color normal)

    printf "\n%s%s%s\n" $c_dir $dir $c_reset

    if test $cd_only -eq 1
        cd $dir
        return 0
    end

    if test (count $cmd_tokens) -eq 0
        cd $dir
        return 0
    end

    set -l cmd_str (string join ' ' $cmd_tokens)
    printf "%s▶ %s%s\n" $c_cmd $cmd_str $c_reset

    set -l threshold $G_AUTORUN_THRESHOLD
    if test -z "$threshold"
        set threshold 20
    end

    set -l score_int (math "round($score)")
    if test $score_int -lt $threshold
        set -l c_prompt (set_color $fish_color_comment 2>/dev/null; or set_color brblack)
        read -P "$c_prompt""Run? [Y/n] " $c_reset confirm
        if test "$confirm" = "n" -o "$confirm" = "N"
            return 1
        end
    end

    cd $dir
    __g_cmd_db_append $dir $cmd_str
    eval $cmd_str
end

function _g_help
    echo "Usage: g [options] [query] [cmd...]"
    echo
    echo "Options:"
    echo "  --help      Show this help message"
    echo "  --version   Show version"
    echo
    echo "Query modes:"
    echo "  g                    Open interactive directory picker"
    echo "  g <query>            Jump to best matching directory"
    echo "  g <query> <cmd...>   Jump to directory and run command"
    echo "  g <query> -          Jump to directory (cd only, no command dispatch)"
    echo "  g <query> -- <cmd...>  Explicitly separate query from command"
    echo
    echo "Interactive picker keys:"
    echo "  Enter      Jump to directory and run command (or cd if none)"
    echo "  Esc        Cancel"
end
