# Getting VSAR into Ubuntu

[VSAR 0.2.0](https://github.com/gabriel-moisa/vsar/releases/tag/v0.2.0) is an independent, unsigned project build. You can install it with APT from the downloaded file. The Ubuntu archive has its own review and publication process. No archive request has been submitted by this release.

## Build and inspect

VSAR uses Debian source format 3.0 (quilt), debhelper and private Python modules in `/usr/share/vsar`. In a clean build environment with source dependencies available, run the following from the repository root.

```sh
sudo apt install build-essential dpkg-dev debhelper dh-python desktop-file-utils appstream lintian
sudo apt build-dep ./
./build-deb.sh
lintian dist/vsar_0.2.0-1_*.changes
appstreamcli validate --no-net --pedantic packaging/*.metainfo.xml
dpkg-deb --info dist/vsar_0.2.0-1_all.deb
```

The build script stages a clean tree and writes the binary package, source package and build records into `dist/`. Keep the original and Debian tarballs beside the `.dsc`. To verify that these files alone are sufficient to build the package, extract and rebuild them in a fresh directory.

```sh
work=$(mktemp -d)
dpkg-source -x dist/vsar_0.2.0-1.dsc "$work/vsar-0.2.0"
(cd "$work/vsar-0.2.0" && dpkg-buildpackage -b -us -uc)
cmp dist/vsar_0.2.0-1_all.deb "$work/vsar_0.2.0-1_all.deb"
```

Run the [test suite](../README.md#testing). In a disposable VM, run the installed-package tests with `autopkgtest dist/vsar_0.2.0-1_all.deb . -- null`. Also install with `./install.sh`, check the launcher and tray, and exercise the real ScreenCast and Screenshot portals. Record and replay an audio/video session on each target desktop. Remove with `sudo apt remove vsar` and check that user captures remain intact.

## Recommended route through Debian

1. Recheck the [Debian archive](https://packages.debian.org/search?keywords=vsar), [WNPP](https://www.debian.org/devel/wnpp/), [Ubuntu archive](https://launchpad.net/ubuntu/+source/vsar) and [Launchpad reports](https://bugs.launchpad.net/ubuntu/+bugs?field.searchtext=vsar). Coordinate with any existing maintainer.
2. Choose a maintainer who will handle public bug reports and new releases. Use their monitored email in `debian/control` and `debian/changelog`. The current GitHub noreply address is a commit identity.
3. On Debian, run `reportbug wnpp` and select **ITP** if taking responsibility for packaging. Choose **RFP** if requesting a volunteer instead. Use the [draft descriptions](packaging-request.md) and retain the public report number.
4. For a Debian upload, review copyright, dependencies and versions. Set the changelog target to `unstable`, add `Closes: #NNNNNN` with the actual ITP number and update the signature and date. Keep the upstream tarball unchanged. Run a clean build against Debian unstable, Lintian, AppStream checks and autopkgtest. The initial local changelog lacks an ITP number by design.
5. Produce a signed source upload including the original tarball. Follow [Debian Mentors](https://mentors.debian.net/intro-maintainers/) to request review and sponsorship if needed. The sponsor can upload to Debian for NEW review.
6. After acceptance in Debian unstable, follow the [Ubuntu new package process](https://ubuntu.com/project/docs/how-ubuntu-is-made/processes/new-packages/). Ubuntu normally syncs new packages before Debian Import Freeze. Later syncs require a request and review. Migration and availability on older LTS releases are separate decisions.

## Direct Ubuntu request

If there is a specific reason to package directly for Ubuntu, explain it in a [Launchpad report](https://bugs.launchpad.net/ubuntu/+filebug) tagged `needs-packaging`. Include the source, license and Debian WNPP link where available. Follow the [Ubuntu sponsorship instructions](https://ubuntu.com/project/docs/contributors/uploading/find-a-sponsor/) for a reviewed upload. New packages undergo archive review. A personal package archive (PPA) is an independent distribution channel.
