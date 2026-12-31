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


def sign_rpms(packages, fingerprint):
    """Sign staging copies and require a signature valid in an isolated RPM database."""
    if not re.fullmatch(r'(?:[A-F0-9]{40}|[A-F0-9]{64})', fingerprint):
        raise ValueError('Use a full uppercase signing key fingerprint.')
    with tempfile.TemporaryDirectory() as work:
        public = Path(work) / 'public.asc'
        subprocess.run(['gpg', '--armor', '--export-options', 'export-minimal',
                        '--output', public, '--export', fingerprint], check=True)
        keys = ['rpmkeys', '--dbpath', str(Path(work) / 'rpm')]
        subprocess.run([*keys, '--import', public], check=True)
        for package in packages:
            # V4 headers let older openSUSE versions verify an RPM 6 build.
            subprocess.run(['rpmsign', '--rpmv4', '--key-id', fingerprint,
                            '--addsign', package], check=True)
            subprocess.run([*keys, '--define', '_pkgverify_level signature',
                            '--checksig', '--verbose', package], check=True)


def inputs(dist):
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
    return files, sources


def stage(dist, target, signing_key=None):
    files, sources = inputs(dist)
    for path in [*files.values(), *sources]:
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError(f'Missing or invalid package: {path}')
        shutil.copyfile(path, target / path.name)
    staged = {k: target / p.name for k, p in files.items()}
    if signing_key is not None:
        sign_rpms([staged['FEDORA'], staged['OPENSUSE']], signing_key)
    installer(staged, target / 'install-vsar.sh')
    sums = ''.join(f'{digest(path)}  {path.name}\n' for path in sorted(target.iterdir()))
    (target / 'VSAR-SHA256SUMS').write_text(sums)
    subprocess.run(['sha256sum', '--strict', '-c', 'VSAR-SHA256SUMS'], cwd=target, check=True)
    if signing_key is not None:
        subprocess.run([ROOT / 'scripts/sign-release.sh', target.resolve(), signing_key], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'dist')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--sign-with', metavar='FINGERPRINT',
                        help='Sign both RPMs before hashing, then sign the final manifest (RPM 6 and GnuPG).')
    args = parser.parse_args()
    output = args.output or args.dist / f'release-{VERSION}'
    if output.exists():
        parser.error(f'{output} already exists. Select a fresh --output directory.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        stage(args.dist, Path(work), args.sign_with)
        Path(work).rename(output)
    print(output)


if __name__ == '__main__':
    main()
