#!/usr/bin/env python3
"""Stage tested binaries in a fresh directory without modifying their build outputs."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.search(r'^__version__ = "(\d+\.\d+\.\d+)"$', (ROOT / 'vsar/__init__.py').read_text(), re.M)[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def installer(artifacts, target):
    text = (ROOT / 'scripts/install-vsar.sh.in').read_text().replace('@VERSION@', VERSION)
    for name, binary in artifacts.items():
        text = text.replace(f'@{name}@', binary.name).replace(f'@{name}_SHA@', digest(binary))
    if re.search(r'@[A-Z_]+@', text):
        raise ValueError("Incomplete package set")
    target.write_text(text)
    target.chmod(0o755)
    subprocess.run(['sh', '-n', target], check=True)


def stage(dist, target):
    v = VERSION
    files = {
        'DEB': dist / f'vsar_{v}-1_all.deb',
        'ARCH': dist / 'arch' / f'vsar-{v}-1-any.pkg.tar.zst',
        'FEDORA': dist / 'rpm/fedora' / f'vsar-{v}-1.fedora.noarch.rpm',
        'OPENSUSE': dist / 'rpm/opensuse' / f'vsar-{v}-1.opensuse.noarch.rpm',
        'FLATPAK': dist / 'flatpak' / f'vsar-{v}-x86_64.flatpak',
    }
    sources = [dist / f'vsar-{v}-installer.tar.gz', dist / f'vsar_{v}.orig.tar.xz',
               dist / f'vsar_{v}-1.debian.tar.xz', dist / f'vsar_{v}-1.dsc',
               dist / 'arch' / f'vsar-{v}.tar.gz']
    for path in [*files.values(), *sources]:
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError(f'Missing or invalid package: {path}')
        shutil.copyfile(path, target / path.name)
    installer({k: target / p.name for k, p in files.items()}, target / 'install-vsar.sh')
    sums = ''.join(f'{digest(path)}  {path.name}\n' for path in sorted(target.iterdir()))
    (target / 'VSAR-SHA256SUMS').write_text(sums)
    subprocess.run(['sha256sum', '-c', 'VSAR-SHA256SUMS'], cwd=target, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'dist')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    output = args.output or args.dist / f'release-{VERSION}'
    if output.exists():
        parser.error(f'{output} already exists. Select a fresh --output directory.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        stage(args.dist, Path(work))
        Path(work).rename(output)
    print(output)


if __name__ == '__main__':
    main()
