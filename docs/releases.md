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

## Prepare a release

1. Update the version in the application, Debian changelog, Arch recipe, RPM spec, man page and AppStream metadata. Check that all package names agree with `vsar/updates.py`.
2. Run `python3 -m unittest discover`, `python3 scripts/test_release.py` and `tests/integration.sh` in the source checkout. Test the actual screen selection dialog on a desktop.
3. Build the [native packages and Flatpak](../README.md) using the same source revision. Put the outputs under `dist/`, preserving the arch, rpm and flatpak subdirectories. Keep previously published assets unchanged.
4. Run `python3 scripts/prepare-release.py`. It creates a new, flat `dist/release-VERSION/` directory, with a version-specific installer and SHA-256 manifest. The installer uses only the package from its own release. The script rejects a missing package and refuses to replace an existing release directory.
5. Test `sh install-vsar.sh --local --verify-only` in the release directory and test an install and an upgrade on disposable systems. Test the AUR recipe with the same archive.
6. Review the files, then use `scripts/sign-release.sh dist/release-VERSION FULL_SIGNING_FINGERPRINT` on a trusted signing machine. It exports the public key, signs the manifest and checks the signature in a temporary keyring. Keep private keys off the build runners.
7. Attach the exact reviewed files to the corresponding GitHub release. Check that the tag matches the package version and verify the downloads again after publication. Do not mix checksums from two builds.

The GitHub Actions workflow runs tests on push and pull requests. A manual run also assembles a complete release artifact. A pushed version tag additionally prepares a draft for review. On a workflow-generated draft, download and verify its assets, sign the existing manifest and add the two signature-related files before publishing. Avoid rebuilding the packages after signing.

## Arch User Repository

Run `./scripts/prepare-aur.sh` as an ordinary user on Arch with makepkg installed after generating the Arch archive. The script derives `dist/aur/PKGBUILD` and `dist/aur/.SRCINFO` from the exact release archive. Once the source archive is public, verify a fresh remote download with `makepkg --verifysource` and test `makepkg --cleanbuild --syncdeps`. Only the two metadata files belong in the AUR repository. Follow the [AUR submission guidelines](https://wiki.archlinux.org/title/AUR_submission_guidelines).
