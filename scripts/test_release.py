"""Run without administrator privileges, network, or a particular Linux distribution."""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

prepare = runpy.run_path(str(Path(__file__).with_name('prepare-release.py')))
VERSION = prepare['VERSION']


class Installer(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.root = Path(tree.name)
        self.packages = {}
        for name in ('DEB', 'ARCH', 'FEDORA', 'OPENSUSE', 'FLATPAK'):
            path = self.root / (name.lower() + '.pkg')
            path.write_bytes(name.encode())
            self.packages[name] = path

        self.installer = self.root / 'install-vsar.sh'
        prepare['installer'](self.packages, self.installer)
        self.installer.write_text(self.installer.read_text().replace('/etc/os-release', './os-release')
                                  .replace('/usr/bin/vsar --version', 'echo installed'))
        self.command('curl', """
while [ "$1" != --output ]; do shift; done
test "$3" = "https://github.com/gabriel-moisa/vsar/releases/download/v$VERSION/${2##*/}"
cp "$STORE/${2##*/}" "$2"
""")
        for name in ('apt-get', 'pacman', 'dnf', 'zypper', 'flatpak'):
            self.command(name, 'echo "${0##*/} $*" >>manager.log')
        self.command('id', 'echo 0')
        self.command('uname', 'echo x86_64')
        self.command('sudo', 'exit 9')
        self.env = dict(os.environ, PATH=str(self.root) + ':/usr/bin:/bin',
                        VERSION=VERSION, STORE=str(self.root))
        self.output = self.root / 'test'
        self.output.mkdir()
        self.log = self.output / 'manager.log'

    def command(self, name, body):
        path = self.root / name
        path.write_text('#!/bin/sh\nset -eu\n' + body + '\n')
        path.chmod(0o755)

    def invoke(self, distro, *options, success=True):
        (self.output / 'os-release').write_text('ID=' + distro + '\n')
        result = subprocess.run(['sh', self.installer, *options], cwd=self.output, env=self.env,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def test_native(self):
        for distro, manager, package in (
            ('ubuntu', 'apt-get', 'deb'), ('debian', 'apt-get', 'deb'),
            ('linuxmint\nID_LIKE="ubuntu debian"', 'apt-get', 'deb'),
            ('cachyos', 'pacman', 'arch'), ('arch', 'pacman', 'arch'),
            ('fedora', 'dnf', 'fedora'), ('opensuse-tumbleweed', 'zypper', 'opensuse')
        ):
            with self.subTest(distro=distro):
                self.invoke(distro)
                line = self.log.read_text().splitlines()[-1]
                self.assertTrue(line.startswith(manager + ' '))
                self.assertTrue(line.endswith('/' + package + '.pkg'))
                self.log.unlink()

    def test_flatpak(self):
        self.invoke('unknown', '--flatpak')
        self.assertIn('flatpak install --user', self.log.read_text())

    def test_bad_input_and_bad_download(self):
        self.invoke('unknown', success=False)
        self.invoke('ubuntu', '--invalid', success=False)
        self.packages['DEB'].write_bytes(b'changed')
        self.assertIn('SHA-256 mismatch', self.invoke('ubuntu', success=False).stderr)
        self.command('curl', 'exit 22')
        self.invoke('ubuntu', success=False)
        self.assertFalse(self.log.exists())

    def test_local(self):
        self.command('curl', 'exit 9')
        self.invoke('cachyos', '--local', '--verify-only')
        self.packages['ARCH'].write_bytes(b'damaged')
        self.invoke('cachyos', '--local', success=False)
        self.assertFalse(self.log.exists())

    def test_download(self):
        self.invoke('cachyos', '--verify-only')
        path = self.output / 'arch.pkg'
        self.assertFalse(path.exists())
        self.invoke('cachyos', '--download-only')
        self.assertEqual(path.read_bytes(), b'ARCH')
        path.write_bytes(b'previous')
        self.invoke('cachyos', '--download-only', success=False)
        self.assertEqual(path.read_bytes(), b'previous')
        self.assertFalse(self.log.exists())


if __name__ == '__main__':
    unittest.main()
