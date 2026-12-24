# Ubuntu packaging and release checklist

VSAR uses Debian source format 3.0 (quilt), debhelper and private Python modules in `/usr/share/vsar`. The current `~local1` package is a project build for testing. A GitHub release does not add VSAR to the Ubuntu archive.

## Build and inspect

In a fresh Ubuntu build environment with source dependencies available, run the following from the repository root.

```sh
sudo apt install build-essential dpkg-dev debhelper dh-python desktop-file-utils appstream lintian
sudo apt build-dep ./
./build-deb.sh
lintian dist/*.changes
appstreamcli validate --no-net --pedantic packaging/*.metainfo.xml
dpkg-deb --info dist/*_all.deb
```

The script uses a temporary staging tree and writes the binary package, source package and build records into `dist/`. The upstream archive contains the application and shell scripts. Use `dpkg-source -x dist/*.dsc` alongside the original and Debian tarballs to reconstruct the complete source package. Run the tests in [the project guide](../README.md#testing) and the installed-package tests from `debian/tests` in a clean VM.

Install with `./install.sh` after building. Check the launcher, tray, camera and both desktop portals in a normal desktop session. Record and replay a real audio/video session for each target release. Remove the application with `sudo apt remove vsar` and check that user captures remain intact.

## Before requesting archive inclusion

1. Check for package name conflicts and existing packaging requests. Provide a monitored maintainer address for distribution correspondence. The GitHub noreply address in the local package is a commit identity.
2. Confirm licensing and copyright, tag the source, publish the upstream archive and verify that the source package rebuilds in a clean environment. Replace the local version and the UNRELEASED changelog entry for a distribution upload.
3. Run Lintian, AppStream validation, autopkgtest and desktop tests on each intended target. Resolve findings and document platform limitations.
4. Follow the [Ubuntu new package process](https://ubuntu.com/project/docs/how-ubuntu-is-made/processes/new-packages/). Ubuntu encourages packaging in Debian first. For a direct Ubuntu request, check for existing Launchpad reports and use the `needs-packaging` tag. Link the source, license and any related Debian packaging request. Follow the [sponsorship process](https://ubuntu.com/project/docs/contributors/uploading/find-a-sponsor/) when upload rights are required.

The project build is unsigned. No package has been submitted to the Ubuntu archive by this release.
