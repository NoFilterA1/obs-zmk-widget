"""
ZMK Bridge — OBS Script
=======================
Starts zmk-bridge.service when OBS loads the script and stops it when OBS exits.

Add via OBS: Tools → Scripts → [+] → select this file.
The keyboard and the layout are chosen in config.toml.
"""

import subprocess

import obspython as obs  # provided by OBS at runtime

SERVICE = "zmk-bridge.service"


def _systemctl(action):
    obs.script_log(obs.LOG_INFO, f"[zmk] {action} {SERVICE}")
    subprocess.Popen(
        ["systemctl", "--user", action, SERVICE],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def script_description():
    return (
        "<b>ZMK Keyboard Widget Bridge</b><br><br>"
        "Runs the key-bridge service together with OBS.<br>"
        "The keyboard and the layout are set in config.toml."
    )


def script_load(settings):
    _systemctl("start")


def script_unload():
    _systemctl("stop")
