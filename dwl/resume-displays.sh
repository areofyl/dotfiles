#!/bin/sh
started=$(date +%s)
log() { logger -t dwl-resume-displays -- "$*"; }
sleep 1
if ! result=$(wlr-randr --output eDP-1 --on --pos 0,0 2>&1); then
    log "Laptop display restore failed: $result"
fi
if outputs=$(wlr-randr 2>&1); then
    if printf '%s\n' "$outputs" | grep -q '^DP-1[[:space:]]'; then
        if ! result=$(wlr-randr --output DP-1 --on --mode 3840x2160@30.000000 --pos 2560,0 2>&1); then
            log "External display restore failed: $result"
        fi
    fi
else
    log "Could not query displays: $outputs"
fi
log "Display restore finished in $(($(date +%s) - started))s"
