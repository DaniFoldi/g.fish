function __g_detect_git
    set -l start_dir $argv[1]
    set -l current $start_dir

    while test "$current" != "/"
        if test -d "$current/.git"
            set -l queue_dir "$HOME/.local/share/g/queue"
            mkdir -p $queue_dir
            set -l queue_file "$queue_dir/git.$fish_pid.(random)"
            echo $current > $queue_file
            return 0
        end
        set current (dirname $current)
    end

    # Edge case: root itself is a git repo
    if test -d "/.git"
        set -l queue_dir "$HOME/.local/share/g/queue"
        mkdir -p $queue_dir
        set -l queue_file "$queue_dir/git.$fish_pid.(random)"
        echo "/" > $queue_file
        return 0
    end

    return 1
end
