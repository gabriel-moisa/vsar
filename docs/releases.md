# Release verification and packaging

## Verify downloads

The release installer has an embedded SHA-256 digest for each supported package. This detects a corrupted or mismatched download. The script itself must come from a trusted source. The application updater uses the digest from the GitHub release API.

For a signed release, download the manifest, its detached signature, and the public key alongside the assets. Check the key fingerprint against a previously trusted copy or an independent source. Run these commands in the directory containing the files.

```sh
gpg --show-keys --fingerprint VSAR-RELEASE-KEY.asc
gpg --import VSAR-RELEASE-KEY.asc
gpg --verify VSAR-SHA256SUMS.asc VSAR-SHA256SUMS
sha256sum --check --ignore-missing VSAR-SHA256SUMS
```

Stop on any error. Check that the installer and the package you intend to use both appear with an OK result. The detached signature covers the manifest, including the script. It does not configure a trusted package repository.

## RPM signatures

The openSUSE updater runs Zypper without a terminal. In a clean Tumbleweed test the transaction stopped on an unsigned package. RPM checks its own trusted keys separately from the detached signature on the file list.

Use `scripts/prepare-release.py --sign-with` on a trusted signing machine with GnuPG and RPM 6. The script works on copies of the RPMs. It uses [V4 compatibility](https://rpm-software-management.github.io/rpm/man/rpmsign.1) on the first signing pass and checks each signature with the exported key in a temporary RPM database. Only then does it compute the installer hashes and create and sign the final manifest. The build outputs remain unchanged.

On each test system, compare the public key's **full fingerprint** against an independently trusted copy. Import it only if you intend to trust that signing key system-wide. Use [rpmkeys](https://rpm.org/docs/latest/man/rpmkeys.8.html) to inspect the package for a valid signature from that key in addition to passing digests.

```sh
gpg --show-keys --fingerprint VSAR-RELEASE-KEY.asc
# Only after independent verification and approval
sudo rpmkeys --import VSAR-RELEASE-KEY.asc
rpmkeys --checksig --verbose ./vsar-*.rpm
```

Use a clean test machine to check the initial install and a signed upgrade. Stop if a signature is missing, untrusted or invalid.

## Prepare a release

1. Update the version in the application, Debian changelog, Arch recipe, RPM spec, man page and AppStream metadata. Check that all package names agree with `vsar/updates.py`.
2. Run `python3 -m unittest discover`, `python3 scripts/test_release.py` and `tests/integration.sh` in the source checkout. Test the screen selection dialog on a desktop.
3. Build the [native packages and Flatpak](../README.md) from the same revision. Keep the original `dist/arch`, `dist/rpm` and `dist/flatpak` layout. Install the Flatpak for your user and run `tests/integration.sh --flatpak` against it.
4. For unsigned checks, run `python3 scripts/prepare-release.py`. It creates a new `dist/release-VERSION/` with packages, source archives, a version-specific installer and a SHA-256 manifest. It rejects missing inputs and refuses to replace an existing release directory.
5. For a signed release, review the original builds and run the following command on a trusted machine. Set `key` to the complete uppercase fingerprint of the approved signing key. Keep the private key off build runners.

   ```sh
   version=$(python3 -c 'from vsar import __version__; print(__version__)')
   python3 scripts/prepare-release.py --sign-with "${key:?Set the signing fingerprint}" \
       --output "dist/release-$version-signed"
   ```

6. [Verify the manifest](#verify-downloads) and [both RPM signatures](#rpm-signatures). Run `sh install-vsar.sh --local --verify-only` from the signed directory. Test a fresh install and an upgrade on disposable systems for each distro. Use the same source archive for the AUR recipe.
7. Attach the exact reviewed files to the corresponding GitHub release. Check that the tag matches the package version and verify the downloads again after publication. Keep previously published assets unchanged.

The helper `scripts/sign-release.sh` covers the manifest only. Changing an RPM after staging invalidates the package digest embedded in the installer. Always stage again from the original build outputs after such a change.

When using the GitHub Actions workflow, a manual run assembles unsigned assets and a version tag prepares a draft for review. Download the assets, check their digests and restore their original layout under `dist/`. Use the signing command above. Replace the RPMs, installer and manifest in the draft and attach the detached signature and public key. Verify the complete draft before publishing.

## Arch User Repository

Run `./scripts/prepare-aur.sh` as an ordinary user on Arch with makepkg installed after generating the Arch archive. The script derives `dist/aur/PKGBUILD` and `dist/aur/.SRCINFO` from the exact release archive. Once the source archive is public, verify a fresh remote download with `makepkg --verifysource` and test `makepkg --cleanbuild --syncdeps`. Only the two metadata files belong in the AUR repository. Follow the [AUR submission guidelines](https://wiki.archlinux.org/title/AUR_submission_guidelines).
