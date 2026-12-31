"""Run without administrator privileges, network, or a particular Linux distribution."""
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

prepare = runpy.run_path(str(Path(__file__).with_name('prepare-release.py')))
VERSION = prepare['VERSION']


class Staging(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.dist = Path(work.name)
        self.output = self.dist / 'release'
        self.files, self.sources = prepare['inputs'](self.dist)
        for path in [*self.files.values(), *self.sources]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(path.name.encode())

    def test_signed_copies_are_hashed_after_signing(self):
        # All signing commands are simulated. No real keyring is accessed.
        commands = []
        key = 'A' * 40

        def capture(args, **kwargs):
            commands.append(Path(args[0]).name)
            if args[0] == 'rpmsign':
                self.assertIn('--rpmv4', args)
                self.assertIn(key, args)
                with args[-1].open('ab') as rpm:
                    rpm.write(b'-signed')
            elif commands[-1] == 'sign-release.sh':
                self.assertTrue((self.output / 'VSAR-SHA256SUMS').is_file())
                self.assertEqual(args[-1], key)

        self.output.mkdir()
        with patch.object(subprocess, 'run', side_effect=capture):
            prepare['stage'](self.dist, self.output, key)
        self.assertEqual(commands.count('rpmsign'), 2)
        self.assertEqual(commands[-1], 'sign-release.sh')
        installer = (self.output / 'install-vsar.sh').read_text()
        sums = (self.output / 'VSAR-SHA256SUMS').read_text().splitlines()
        self.assertEqual(len(sums), 11)
        for name, original in self.files.items():
            contents = original.name.encode()
            self.assertEqual(original.read_bytes(), contents)
            if name in ('FEDORA', 'OPENSUSE'):
                contents += b'-signed'
            digest = hashlib.sha256(contents).hexdigest()
            self.assertIn(digest, installer)
            self.assertIn(f'{digest}  {original.name}', sums)

    def test_incomplete_or_failed_release_stays_private(self):
        command = [sys.executable, Path(__file__).with_name('prepare-release.py'),
                   '--dist', self.dist, '--output', self.output]
        for problem in ('bad key', 'missing file', 'symlink'):
            with self.subTest(problem=problem):
                extra = []
                if problem == 'bad key':
                    extra = ['--sign-with', 'invalid']
                elif problem == 'missing file':
                    self.sources[0].unlink()
                else:
                    self.sources[0].unlink(missing_ok=True)
                    self.sources[0].symlink_to(self.sources[1])
                result = subprocess.run([*command, *extra], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.output.exists())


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
        self.assertNotIn('--no-deps', self.log.read_text())

    def test_local_flatpak_with_and_without_runtime(self):
        self.command('curl', 'exit 9')
        self.command('flatpak', """
if [ "$1" = info ]; then
    test "$2" = org.gnome.Platform//50
    test "$RUNTIME" = present
    exit
fi
echo "$*" >>manager.log
""")
        for state in ('present', 'absent'):
            with self.subTest(runtime=state):
                self.env['RUNTIME'] = state
                self.invoke('unknown', '--local', '--flatpak')
                args = self.log.read_text().split()
                self.assertEqual(args[:3], ['install', '--user', '--reinstall'])
                self.assertEqual('--no-deps' in args, state == 'present')
                self.assertEqual('--no-related' in args, state == 'present')
                self.assertTrue(args[-1].endswith('/flatpak.pkg'))
                self.log.unlink()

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
