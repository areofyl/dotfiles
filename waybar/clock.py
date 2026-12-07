#!/usr/bin/env python3
"""Streaming clock: minute ticks normally, second ticks in detailed mode."""
import calendar
from datetime import datetime
import fcntl
import html
import json
import os
from pathlib import Path
import select
import socket
import sys
import time


def calendar_tooltip(now, offset):
    year, month = divmod(now.year * 12 + now.month - 1 + offset, 12)
    month += 1
    lines = [f"<b>{calendar.month_name[month]} {year}</b>", "Mo Tu We Th Fr Sa Su"]
    for week in calendar.Calendar().monthdayscalendar(year, month):
        cells = []
        for day in week:
            cell = f"{day:2}" if day else "  "
            if day and (year, month, day) == (now.year, now.month, now.day):
                cell = f"<u>{cell}</u>"
            cells.append(cell)
        lines.append(" ".join(cells))
    return "<span font_family='FantasqueSansM Nerd Font Mono'>" + "\n".join(lines) + "</span>"


def payload(now, detailed, offset):
    fmt = "[%I:%M:%S %p - %A, %B %d, %Y]" if detailed else "[%I:%M %p]"
    return {"text": html.escape(now.strftime(fmt)),
            "tooltip": calendar_tooltip(now, offset),
            "class": "detailed" if detailed else "normal"}


def next_tick(timestamp, detailed):
    interval = 1 if detailed else 60
    return interval - timestamp % interval


def main():
    action, output = sys.argv[1:]
    if action not in {"stream", "toggle", "previous", "next"} or output not in {"eDP-1", "DP-1"}:
        raise SystemExit("Invalid clock action or output")
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    directory = runtime / "waybar-clock"
    directory.mkdir(mode=0o700, exist_ok=True)
    address = directory / f"{output}.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
        if action != "stream":
            channel.sendto(action.encode(), str(address))
            return
        # Avoid replacing a live helper's socket if Waybar is started twice.
        with (directory / f"{output}.lock").open("w") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            address.unlink(missing_ok=True)
            channel.bind(str(address))
            detailed, offset = False, 0
            try:
                while True:
                    print(json.dumps(payload(datetime.now(), detailed, offset)), flush=True)
                    readable, _, _ = select.select([channel], [], [], next_tick(time.time(), detailed))
                    if readable:
                        command = channel.recv(32).decode()
                        if command == "toggle":
                            detailed = not detailed
                        elif command == "previous":
                            offset = max(-1200, offset - 1)
                        elif command == "next":
                            offset = min(1200, offset + 1)
            except BrokenPipeError:
                # Waybar closed the stream, for example during a reload.
                os._exit(0)
            finally:
                address.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
