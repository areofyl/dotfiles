#!/usr/bin/env python3
"""One bounded reconnect attempt; scheduled by the user systemd timer."""
import os
import subprocess
import sys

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
    if ready:
        # No scanning, pairing, powering on, or disconnecting other devices.
        query("--timeout", "6", "connect", DEVICE, timeout=8)


if __name__ == "__main__":
    main()
