function __g_widget
    set -l initial_query (commandline -t)

    # -- Build flat list of (path, cmd, dscore, cscore) entries --
    set -l entries
    set -l dir_scores

    for item in (__g_query)
        set -l parts (string split '|' -- $item)
        set -a dir_scores "$parts[2]|$parts[1]"
    end

    set -l cmd_db "$HOME/.local/share/g/cmd_db"
    set -l dirs_with_cmds

    if test -f $cmd_db
        while read -l line
            set -l p (string split '|' -- $line)
            set -l d $p[1]
            set -l c $p[2]
            set -l cscore $p[3]
            set -a dirs_with_cmds $d

            set -l dscore 0
            for ds in $dir_scores
                set -l dsp (string split '|' -- $ds)
                if test "$dsp[1]" = "$d"
                    set dscore $dsp[2]
                    break
                end
            end

            set -a entries "$d|$c|$dscore|$cscore"
        end < $cmd_db
    end

    for ds in $dir_scores
        set -l dsp (string split '|' -- $ds)
        set -l d $dsp[1]
        set -l dscore $dsp[2]
        if not contains $d $dirs_with_cmds
            set -a entries "$d||$dscore|0"
        end
    end

    if test (count $entries) -eq 0
        echo "g: no directory matches found" >&2
        commandline -f repaint
        return 1
    end

    set entries (printf "%s\n" $entries | sort -t'|' -k3,3nr -k4,4nr)

    # -- Hand off to Python (single invocation, zero fork per key) --
    set -l entries_file (mktemp)
    set -l result_file (mktemp)
    printf "%s\n" $entries > $entries_file

    python3 (status dirname)/__g_widget.py "$initial_query" $entries_file $result_file
    set -l status_code $status

    set -l result (cat $result_file)
    rm -f $entries_file $result_file

    set -l parts (string split '|' -- $result)
    set -l action $parts[1]
    set -l path $parts[2]
    set -l cmd $parts[3]

    switch $action
        case RUN
            cd "$path"
            if test -n "$cmd"
                __g_cmd_db_append "$path" "$cmd"
                eval "$cmd"
            end
        case INSERT
            cd "$path"
            if test -n "$cmd"
                __g_cmd_db_append "$path" "$cmd"
                commandline -r "$cmd"
            end
        case '*'
            # CANCEL or unknown — nothing to do
    end

    commandline -f repaint
    return $status_code
end
