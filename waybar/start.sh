#!/bin/sh
# Load the GTK3 geometry helper only in Waybar, not in other desktop apps.
module="$HOME/.local/lib/glance/libglance-anchor.so"
if [ -f "$module" ]; then
    export GTK3_MODULES="${GTK3_MODULES:+$GTK3_MODULES:}$module"
fi
exec /usr/bin/waybar "$@"
