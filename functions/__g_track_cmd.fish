function __g_cmd_db_append
    set -l dir $argv[1]
    set -l cmd (string join ' ' $argv[2..-1])
    set -l cmd_db "$HOME/.local/share/g/cmd_db"
    set -l epoch (date +%s)

    # Skip empty commands
    if test -z "$cmd"
        return 0
    end

    # Skip commands starting with "g" (g.fish invocations)
    if string match -q "g*" "$cmd"
        return 0
    end

    mkdir -p (dirname $cmd_db)

    set -l temp (mktemp)
    set -l found 0

    if test -f $cmd_db
        while read -l line
            set -l parts (string split '|' $line)
            if test "$parts[1]" = "$dir"; and test "$parts[2]" = "$cmd"
                set found 1
                set parts[3] (math $parts[3] + 1)
                set parts[4] $epoch
                set line "$parts[1]|$parts[2]|$parts[3]|$parts[4]"
            end
            echo $line >> $temp
        end < $cmd_db
    end

    if test $found -eq 0
        echo "$dir|$cmd|1|$epoch" >> $temp
    end

    mv $temp $cmd_db

    # Trim if exceeds max
    set -q G_CMD_DB_MAX; or set -l G_CMD_DB_MAX 5000
    set -l count (wc -l < $cmd_db | string trim)
    if test $count -gt $G_CMD_DB_MAX
        set -l trim_tmp (mktemp)
        sort -t'|' -k4,4nr $cmd_db | head -n $G_CMD_DB_MAX > $trim_tmp
        mv $trim_tmp $cmd_db
    end
end

function __g_track_cmd --on-event fish_preexec
    __g_cmd_db_append (pwd -P) $argv[1]
end
