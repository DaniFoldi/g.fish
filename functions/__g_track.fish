function __g_track --on-event fish_prompt
    set -l dir (pwd -P)
    set -l db "$HOME/.local/share/g/db"
    set -l epoch (date +%s)

    mkdir -p (dirname $db)

    set -l temp (mktemp)
    set -l found 0

    if test -f $db
        while read -l line
            set -l parts (string split '|' $line)
            if test "$parts[1]" = "$dir"
                set found 1
                set parts[2] (math $parts[2] + 1)
                set parts[3] $epoch
                set line "$parts[1]|$parts[2]|$parts[3]|$parts[4]"
            end
            echo $line >> $temp
        end < $db
    end

    if test $found -eq 0
        echo "$dir|1|$epoch|0" >> $temp
    end

    mv $temp $db

    # Trim DB if it exceeds max entries (keep most recently visited)
    set -q G_DB_MAX; or set -l G_DB_MAX 2000
    set -l count (wc -l < $db | string trim)
    if test $count -gt $G_DB_MAX
        set -l trim_tmp (mktemp)
        sort -t'|' -k3,3nr $db | head -n $G_DB_MAX > $trim_tmp
        mv $trim_tmp $db
    end

    __g_detect_git $dir &
end
