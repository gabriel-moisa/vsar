"""Resolve default devices late and keep explicit selections by PulseAudio name."""
import json
import subprocess


def pactl(*args):
    try:
        result = subprocess.run(["pactl", *args], timeout=3, check=True,
                                capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Check your audio server and the pactl command.") from exc
    return result.stdout.strip()


def available(kind):
    try:
        devices = json.loads(pactl("-f", "json", "list", kind + "s"))
    except ValueError as exc:
        raise RuntimeError("Audio device list unavailable.") from exc
    choices = {}
    for item in devices:
        name = item["name"]
        if kind == "source" and (name.endswith(".monitor") or
                                 item.get("properties", {}).get("device.class") == "monitor"):
            continue
        source = name
        if kind == "sink":
            source = item.get("monitor_source") or name + ".monitor"
        choices[name] = (item.get("description") or name, source)
    return choices


def audio_devices(system, microphone, output=None, mic=None):
    devices = []
    for enabled, kind, selected, title in (
        (system, "sink", output, "Audio output"),
        (microphone, "source", mic, "Microphone"),
    ):
        if not enabled:
            continue
        name = selected or pactl("get-default-" + kind)
        choices = available(kind)
        if name not in choices:
            raise RuntimeError(f"{title} is unavailable. Choose another device.")
        devices.append(choices[name][1])
    return devices
