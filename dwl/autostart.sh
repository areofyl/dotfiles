#!/bin/sh

export ZDOTDIR="$HOME/.config/zsh"

# cursor theme
export XCURSOR_THEME=macOS-Tahoe
export XCURSOR_SIZE=24

# Use the login session directly, even if /etc/environment still forces seatd.
export LIBSEAT_BACKEND=logind

# portal (file chooser, etc.)
export XDG_CURRENT_DESKTOP=sway
export GTK_USE_PORTAL=1

# bemenu theming
export BEMENU_OPTS="-i -c -W 0.4 -l 15 --binding vim --fn 'FantasqueSansM Nerd Font Mono 15' --tb '#1e1e1e' --tf '#ffffff' --fb '#1e1e1e' --ff '#ffffff' --nb '#1e1e1e' --nf '#ffffff' --hb '#333333' --hf '#ffffff' --sb '#333333' --sf '#ffffff'"

# clean up stale state
pkill -f 'tail.*dwl-status' 2>/dev/null
pkill -f 'cat /tmp/dwl-status' 2>/dev/null
rm -f /tmp/dwl-status

# start dwl under a D-Bus session (needed for xdg-desktop-portal)
# Recover from an isolated crash. Return to greetd after three short runs.
exec dbus-run-session sh -c '
    failures=0
    while true; do
        started=$(date +%s)
        /usr/local/bin/dwl -s "$HOME/.config/dwl/startup.sh" 2>>/tmp/dwl-error.log
        rc=$?
        if [ "$rc" -eq 0 ]; then
            exit 0
        fi
        if [ "$(($(date +%s) - started))" -ge 30 ]; then
            failures=0
        else
            failures=$((failures + 1))
        fi
        if [ "$failures" -ge 3 ]; then
            echo "[$(date)] dwl failed three times (code $rc), returning to greetd" >>/tmp/dwl-error.log
            exit "$rc"
        fi
        echo "[$(date)] dwl exited (code $rc), restarting..." >> /tmp/dwl-error.log
        sleep 1
    done
'
