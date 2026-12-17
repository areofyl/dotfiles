#!/usr/bin/env python3
"""One bounded reconnect attempt; scheduled by the user systemd timer."""
import os
import subprocess
import sys
import time
from pathlib import Path

DEVICE = "F0:04:E1:D6:E5:01"


def query(*args, timeout=3):
    try:
        result = subprocess.run(
            ["/usr/bin/bluetoothctl", *args], capture_output=True, text=True,
            timeout=timeout, env={**os.environ, "LC_ALL": "C", "TERM": "dumb"},
        )
        return result.stdout if result.returncode == 0 else ""
    except subprocess.TimeoutExpired:
        return ""


def properties(output):
    return {key.strip(): value.strip()
            for line in output.splitlines() if ": " in line
            for key, value in [line.split(": ", 1)]}


def eligible():
    adapter = properties(query("show"))
    if adapter.get("Powered") != "yes":
        return False
    device = properties(query("info", DEVICE))
    return (device.get("Paired") == "yes"
            and device.get("Blocked") == "no"
            and device.get("Connected") == "no")


def main():
    ready = eligible()
    if "--check" in sys.argv:
        print("Reconnect eligible" if ready else "No reconnect needed/allowed")
        return
    state = Path(os.environ["XDG_RUNTIME_DIR"]) / "airpods-retry"
    if not ready:
        state.unlink(missing_ok=True)
        return
    # The system service owns the first connection attempt after wake.
    status = subprocess.run(
        ["/usr/bin/systemctl", "show", "-p", "ActiveState", "--value",
         "bluetooth-resume.service"], text=True, capture_output=True, timeout=2)
    if status.stdout.strip() not in ("inactive", "failed"):
        return
    now = time.clock_gettime(time.CLOCK_BOOTTIME)
    try:
        failures, deadline = map(int, state.read_text().split())
        if deadline > now:
            return
    except (FileNotFoundError, ValueError):
        failures = 0
    # No scanning, pairing, powering on, or disconnecting other devices.
    query("--timeout", "6", "connect", DEVICE, timeout=8)
    if properties(query("info", DEVICE, timeout=2)).get("Connected") == "yes":
        state.unlink(missing_ok=True)
        return
    delay = (15, 30, 60, 120)[min(failures, 3)]
    deadline = int(time.clock_gettime(time.CLOCK_BOOTTIME)) + delay
    state.write_text(f"{failures + 1} {deadline}")
    print(f"AirPods connection unconfirmed, waiting at least {delay}s")


if __name__ == "__main__":
    main()
