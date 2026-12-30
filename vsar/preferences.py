"""Small, private preferences file. Recording must also work without it."""
import json
import os
from pathlib import Path
import tempfile

from gi.repository import GLib


def location():
    return Path(GLib.get_user_config_dir()) / "vsar" / "preferences.json"


def read():
    try:
        with location().open(encoding="utf-8") as file:
            data = json.loads(file.read(65536))
        if isinstance(data, dict):
            return {key: value for key, value in data.items()
                    if type(value) is int or (isinstance(value, str) and "\x00" not in value
                                              and value.isprintable())}
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def write(data):
    path = location()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
        pending = Path(file.name)
        try:
            json.dump(data, file, indent=2)
            file.flush()
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)
