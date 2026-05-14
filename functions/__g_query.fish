function __g_query
    set -l query $argv[1]
    set -l db "$HOME/.local/share/g/db"
    set -l queue_dir "$HOME/.local/share/g/queue"
    set -l lambda 0.001

    if not test -f $db
        return 1
    end

    # Merge pending git-detection queue files into the main DB
    set -l queue_files $queue_dir/git.*
    if test (count $queue_files) -gt 0; and test -f $queue_files[1]
        set -l git_roots
        for f in $queue_files
            if test -f $f
                read -l git_root < $f
                if not contains $git_root $git_roots
                    set -a git_roots $git_root
                end
                rm -f $f
            end
        end

        if test (count $git_roots) -gt 0
            set -l temp (mktemp)
            while read -l line
                set -l parts (string split '|' $line)
                set -l path $parts[1]
                set -l is_git 0

                for root in $git_roots
                    if string match -q "$root/*" $path; or test "$path" = "$root"
                        set is_git 1
                        break
                    end
                end

                if test $is_git -eq 1
                    set line "$parts[1]|$parts[2]|$parts[3]|1"
                end
                echo $line >> $temp
            end < $db
            mv $temp $db
        end
    end

    # Compute decayed scores and apply optional filter
    set -l now (date +%s)
    set -l results

    while read -l line
        set -l parts (string split '|' $line)
        set -l path $parts[1]
        set -l score $parts[2]
        set -l last_visit $parts[3]
        set -l is_git $parts[4]

        # Skip deleted or moved directories
        if not test -d "$path"
            continue
        end

        set -l adjusted_score
        if test "$is_git" = "1"
            set adjusted_score (math "$score * exp(-($lambda / 3) * ($now - $last_visit) / 3600.0)")
        else
            set adjusted_score (math "$score * exp(-$lambda * ($now - $last_visit) / 3600.0)")
        end

        # Filter by query substring (case-insensitive)
        if test -n "$query"
            if not string match -qi "*$query*" "$path"
                continue
            end
        end

        set -a results "$adjusted_score|$path"
    end < $db

    if test (count $results) -eq 0
        return 1
    end

    printf "%s\n" $results | sort -t'|' -k1,1nr
end
