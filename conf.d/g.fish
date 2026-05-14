# g.fish — initialization

# Default configuration
set -q G_AUTORUN_THRESHOLD; or set -g G_AUTORUN_THRESHOLD 20
set -q G_DB_MAX; or set -g G_DB_MAX 2000
set -q G_CMD_DB_MAX; or set -g G_CMD_DB_MAX 5000

# Widget keybind (default Ctrl+Shift+G)
# Your terminal may send different bytes for Ctrl+Shift+G.
# Override by setting G_BIND_WIDGET in config.fish before this file loads.
set -q G_BIND_WIDGET; or set -g G_BIND_WIDGET \cG

# Disable terminal flow control so Ctrl+Q is bindable
if status is-interactive
    stty -ixon 2>/dev/null
end

# Preload event handlers so they register immediately
functions -q __g_track __g_track_cmd

# Bind the interactive picker widget
if status is-interactive
    bind $G_BIND_WIDGET __g_widget
end
