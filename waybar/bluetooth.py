#!/usr/bin/env python3
"""Report BlueZ connection state as properly escaped Waybar JSON."""
import json
import os
import subprocess


def query(*args):
    try:
        result = subprocess.run(
            ["bluetoothctl", *args], capture_output=True, text=True,
            timeout=2, check=False, env={**os.environ, "LC_ALL": "C"},
        )
        return result.stdout if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def status():
    if "Powered: yes" not in query("show"):
        return {"text": "[--]", "class": "off"}
    # BlueZ filters this list by actual Connected state, not the selected device.
    names = []
    for line in query("devices", "Connected").splitlines():
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == "Device":
            names.append(parts[2].removesuffix(" - Find My"))
    if names:
        return {"text": "[" + ", ".join(names) + "]", "class": "connected"}
    return {"text": "[bt]", "class": "on"}


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False))
