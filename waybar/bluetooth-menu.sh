#!/bin/sh
# A small, click-open power menu; Escape leaves Bluetooth unchanged.
export LC_ALL=C
state=$(timeout 3 bluetoothctl show 2>/dev/null) || {
    notify-send Bluetooth 'Could not read Bluetooth adapter status'
    exit 1
}
case "$state" in
    *'Powered: yes'*) label='Turn Bluetooth off'; power=off ;;
    *'Powered: no'*) label='Turn Bluetooth on'; power=on ;;
    *) notify-send Bluetooth 'No Bluetooth adapter available'; exit 1 ;;
esac

if [ "${1:-}" != --toggle ]; then
    choice=$(printf '%s\n' "$label" | bemenu -p 'Bluetooth:' -l 1) || exit 0
    [ "$choice" = "$label" ] || exit 0
fi
if timeout 5 bluetoothctl power "$power"; then
    notify-send Bluetooth "Powered $power"
else
    notify-send Bluetooth "Could not turn Bluetooth $power"
    exit 1
fi
