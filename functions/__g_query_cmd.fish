function __g_query_cmd
    set -l dir $argv[1]
    set -l cmd_db "$HOME/.local/share/g/cmd_db"

    if not test -f $cmd_db
        return 1
    end

    set -l results

    while read -l line
        set -l parts (string split '|' $line)
        if test "$parts[1]" = "$dir"
            set -a results "$parts[3]|$parts[2]"
        end
    end < $cmd_db

    if test (count $results) -eq 0
        return 1
    end

    printf "%s\n" $results | sort -t'|' -k1,1nr | cut -d'|' -f2
end
