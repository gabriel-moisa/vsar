"""Save a copy of the portal image without modifying the original."""

from datetime import datetime
import os
from pathlib import Path
import tempfile

import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio


def save_png(uri, folder):
    source = Gio.File.new_for_uri(uri).get_path()
    if not source:
        raise ValueError("The portal did not return a local image.")
    image = GdkPixbuf.Pixbuf.new_from_file(source)
    prefix = datetime.now().strftime("Captura-%Y%m%d-%H%M%S-")
    fd, filename = tempfile.mkstemp(prefix=prefix, suffix=".png.part", dir=folder)
    os.close(fd)
    temp = Path(filename)
    try:
        image.savev(filename, "png", ["compression"], ["3"])
        return temp.rename(temp.with_suffix(""))
    finally:
        temp.unlink(missing_ok=True)
