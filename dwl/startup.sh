#!/bin/sh
# launched by dwl -s (dwl pipes status to our stdin)

# kill stale processes from a previous crashed session
pkill -x swaybg 2>/dev/null
pkill -x waybar 2>/dev/null
pkill -x swayidle 2>/dev/null
pkill -f 'xdg-desktop-portal' 2>/dev/null
pkill -f 'bar.sh produce-tags' 2>/dev/null
pkill -f 'glance watch' 2>/dev/null
pkill -f 'lock.sh --listen' 2>/dev/null
pkill -f 'gdbus.*login1.*session' 2>/dev/null
pkill -f 'gdbus.*login1$' 2>/dev/null
pkill -f 'lock.sh' 2>/dev/null
rm -f /tmp/dwl-status "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/dwl-locked"

# external display: force 2560x1440 if connected (preferred 4K@30 broken on apple-dcp)
if wlr-randr 2>/dev/null | grep -q '^DP-1[[:space:]]'; then
    wlr-randr --output eDP-1 --pos 0,0 --output DP-1 --mode 3840x2160@30.000000 --pos 2560,0 &
else
    wlr-randr --output eDP-1 --pos 0,0 &
fi

sleep 1

# monitor hotplug watcher (polls for DP-1)
(
    prev=""
    while true; do
        curr=$(wlr-randr 2>/dev/null | grep -c '^DP-1[[:space:]]')
        if [ "$curr" != "$prev" ] && [ "$curr" -gt 0 ]; then
            sleep 0.5
            wlr-randr --output eDP-1 --pos 0,0 --output DP-1 --mode 3840x2160@30.000000 --pos 2560,0
        fi
        prev="$curr"
        sleep 2
    done
) &

# portal (file chooser, screenshare, etc.)
dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP DISPLAY
/usr/libexec/xdg-desktop-portal-termfilechooser &
/usr/libexec/xdg-desktop-portal-gtk &
/usr/libexec/xdg-desktop-portal-wlr &
sleep 1 && /usr/libexec/xdg-desktop-portal -r &

# wallpaper
swaybg -i /home/aarav/Pictures/wallpapers/clouds.jpg -m fill &
# Prepare the persistent lock-screen background before the first lock.
/usr/bin/lockscreen --prepare-background &

# idle + lock + lock before suspend (lid close)
swayidle -w \
    timeout 300 'brightnessctl -s && brightnessctl set 10%' \
        resume 'brightnessctl -r' \
    timeout 360 '/home/aarav/.config/custom-lock/lock.sh' \
    timeout 600 '/home/aarav/.config/custom-lock/suspend.sh' \
    before-sleep '/home/aarav/.config/custom-lock/lock.sh' \
    after-resume 'sh /home/aarav/.config/dwl/resume-displays.sh' &

# listen for power button / loginctl lock-session (delay for session registration)
(sleep 3 && /home/aarav/.config/custom-lock/lock.sh --listen) &

# tag state producer (writes /tmp/dwl-tags-state, signals waybar)
~/.config/waybar/bar.sh produce-tags &

# glance file watcher (transient waybar widget for new screenshots/downloads)
~/.local/bin/glance watch &

# status bar
~/.config/waybar/start.sh > /dev/null 2>&1 &

# Quill keeps counting without opening a window.
/home/aarav/Projects/quill/quill --background &

# forward dwl status (our stdin) to file for waybar's tail -f
# must stay in foreground to keep the stdin pipe alive
exec cat > /tmp/dwl-status
