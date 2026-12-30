"""Opt-in stable release checks and explicit, package-managed upgrades."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from . import __version__
from .i18n import tr

REPO = "gabriel-moisa/vsar"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
LIMIT = 64 * 1024 * 1024


class ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != "https" or url.netloc not in (
                "github.com", "api.github.com", "release-assets.githubusercontent.com",
                "objects.githubusercontent.com"):
            raise ValueError(tr("Unexpected download location"))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    return build_opener(ReleaseRedirect()).open(url, timeout=15)


def system():
    if Path("/.flatpak-info").exists():
        return "flatpak"
    try:
        info = platform.freedesktop_os_release()
    except (AttributeError, OSError):
        return ""
    ids = {info.get("ID"), *info.get("ID_LIKE", "").split()}
    for family, matches in (("arch", {"arch", "cachyos"}), ("deb", {"debian", "ubuntu"}),
                            ("opensuse", {"suse", "opensuse", "opensuse-tumbleweed", "opensuse-leap"}),
                            ("fedora", {"fedora"})):
        if ids & matches:
            return family
    return ""


def package_name(kind, version):
    return {"deb": f"vsar_{version}-1_all.deb",
            "arch": f"vsar-{version}-1-any.pkg.tar.zst",
            "fedora": f"vsar-{version}-1.fedora.noarch.rpm",
            "opensuse": f"vsar-{version}-1.opensuse.noarch.rpm",
            "flatpak": f"vsar-{version}-{platform.machine()}.flatpak"}.get(kind, "")


@dataclass(frozen=True)
class Release:
    tag: str
    kind: str
    name: str = ""
    digest: str = ""
    size: int = 0

    @property
    def newer(self):
        return tuple(map(int, self.tag.lstrip("v").split("."))) > tuple(map(int, __version__.split(".")))

    def status(self):
        if not self.newer:
            return tr("No newer release") + " · VSAR " + __version__
        text = tr("New release available") + " · " + self.tag
        return text + "\n" + (self.name or tr("No verified package for this system"))


def check():
    with fetch(API) as response:
        data = json.loads(response.read(1024 * 1024))
    tag = data["tag_name"]
    if data.get("draft") or data.get("prerelease") or not re.fullmatch(r"v?[0-9]{1,6}(\.[0-9]{1,6}){2}", tag):
        raise ValueError(tr("Invalid version"))
    kind = system()
    name = package_name(kind, tag.lstrip("v"))
    for item in data.get("assets", []):
        digest, size = item.get("digest") or "", item.get("size", 0)
        if (name and item.get("name") == name and re.fullmatch("sha256:[a-f0-9]{64}", digest)
                and isinstance(size, int) and 0 < size <= LIMIT):
            return Release(tag, kind, name, digest[7:], size)
    return Release(tag, kind)


def download(release, directory):
    if (not release.newer or not release.name or release.kind != system()
            or release.name != package_name(release.kind, release.tag.lstrip("v"))):
        raise ValueError(tr("No verified package for this system"))
    path = Path(directory) / release.name
    digest = hashlib.sha256()
    url = f"{RELEASES}/download/{release.tag}/{release.name}"
    with fetch(url) as stream, path.open("xb") as output:
        while chunk := stream.read(65536):
            if output.tell() + len(chunk) > min(LIMIT, release.size):
                raise ValueError(tr("Package verification failed"))
            output.write(chunk)
            digest.update(chunk)
    if path.stat().st_size != release.size or digest.hexdigest() != release.digest:
        raise ValueError(tr("Package verification failed"))
    return path


def install(release, gui):
    with tempfile.TemporaryDirectory(prefix="vsar-update-") as directory:
        path = download(release, directory)
        if release.kind == "flatpak":
            # Use the desktop portal to let the host software center handle the bundle.
            saved = Path(os.getenv("XDG_CACHE_HOME", Path.home()/".cache")) / "vsar"
            saved.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=saved, delete=False) as copy:
                with path.open("rb") as src:
                    shutil.copyfileobj(src, copy)
            target = saved / path.name
            os.replace(copy.name, target)
            return target
        tool = {"deb": ["/usr/bin/apt-get", "--no-remove", "-y", "install"],
                "arch": ["/usr/bin/pacman", "-U", "--noconfirm"],
                "fedora": ["/usr/bin/dnf", "-y", "install"],
                "opensuse": ["/usr/bin/zypper", "--non-interactive", "install"]}[release.kind]
        auth = ["/usr/bin/pkexec"] if gui else ["/usr/bin/sudo"]
        if os.getuid() == 0:
            auth = []
        result = subprocess.run([*auth, *tool, str(path)])
        if result.returncode:
            raise RuntimeError(tr("Installation cancelled or failed. Check your package manager."))


def cli(apply=False):
    try:
        release = check()
        print(release.status())
        if not apply or not release.newer:
            return 0
        if not release.name:
            return 1
        if input(tr("Install this update? [y/N] ")).strip().lower() not in ("y", "yes", "d", "da"):
            return 0
        bundle = install(release, gui=False)
        if bundle:
            from gi.repository import Gio
            Gio.AppInfo.launch_default_for_uri(bundle.as_uri(), None)
        else:
            print(tr("Update installed. Restart VSAR."))
        return 0
    except Exception as exc:
        print(tr("Update failed") + " · " + str(exc), file=sys.stderr)
        return 1
