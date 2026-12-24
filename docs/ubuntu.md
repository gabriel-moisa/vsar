# Getting VSAR into Ubuntu

[VSAR 0.2.0](https://github.com/gabriel-moisa/vsar/releases/tag/v0.2.0) is an independent, unsigned project build. You can install it with APT from the downloaded file. The Ubuntu archive has its own review and publication process.

## Submission status on 24 December 2026

Debian closed [ITP #1158935](https://bugs.debian.org/1158935) and [sponsorship request #1158943](https://bugs.debian.org/1158943) on 24 December 2026. The reviewer invited the project to return once it can show established use and continued maintenance. There is no active Debian review or scheduled Ubuntu release.

For now, use [GitHub Releases](https://github.com/gabriel-moisa/vsar/releases). Reports from people using VSAR on different desktops, fixes linked to [issues](https://github.com/gabriel-moisa/vsar/issues) and release notes can help document how the project develops.

The signed source package [vsar 0.2.0-1](https://mentors.debian.net/package/vsar/) was submitted to Debian Mentors. Upload #2 corresponds to [packaging commit b4f561f](https://github.com/gabriel-moisa/vsar/commit/b4f561f4952ffecbbbf52de4f153745dbf2682b1). Both uploads have the same version. The SHA-256 digest of the signed source description for upload #2 is `71c889de3401d11bd2aec8ff5daa15b0c5a4dea4bf8ee48f76048151fd358f4d`. The original tarball is unchanged. The experimental Lintian tag on `debian/watch` concerns signature checking for upstream downloads.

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

## Rebuild the proposed Debian source

Keep the development checkout and the Debian packaging branch separate. Use the original release archive for Debian. Creating another archive with the same version and a different timestamp will change its checksum. Run these commands from the VSAR Git repository with the Debian build dependencies installed.

```sh
git fetch origin debian/latest
work=$(mktemp -d)
git archive FETCH_HEAD debian | tar -xf - -C "$work"
(
  cd "$work"
  curl -fLO https://github.com/gabriel-moisa/vsar/releases/download/v0.2.0/vsar_0.2.0.orig.tar.xz
  echo '507fce912b91dffc47f71e017ed604cff52b89f5a7ba21055a6c1782053e5bc4  vsar_0.2.0.orig.tar.xz' | sha256sum -c -
  tar -xf vsar_0.2.0.orig.tar.xz
  mv debian vsar-0.2.0/
  cd vsar-0.2.0
  dpkg-buildpackage -S -sa -us -uc
)
```

Rebuild the resulting `.dsc` in Debian unstable, run Lintian on the source and binary changes, and run autopkgtest in an isolated testbed. Only sign and submit the source changes after review. Keep private keys outside the repository.

## Recommended route through Debian

These steps are for a future submission once there is evidence of sustained use and maintenance.

1. Recheck the [Debian archive](https://packages.debian.org/search?keywords=vsar), [WNPP](https://www.debian.org/devel/wnpp/), [Ubuntu archive](https://launchpad.net/ubuntu/+source/vsar) and [Launchpad reports](https://bugs.launchpad.net/ubuntu/+bugs?field.searchtext=vsar). Coordinate with any existing maintainer.
2. Choose a maintainer who will handle public bug reports and new releases. Use their monitored email in `debian/control` and `debian/changelog`. The GitHub release uses a noreply commit identity. The Debian packaging branch uses the public ITP contact.
3. On Debian, run `reportbug wnpp` and select **ITP** if taking responsibility for packaging. Choose **RFP** if requesting a volunteer instead. Review the [previous reports](packaging-request.md) before filing anything.
4. For a Debian upload, review copyright, dependencies and versions. Set the changelog target to `unstable`, add `Closes: #NNNNNN` with the actual ITP number and update the signature and date. Keep the upstream tarball unchanged. Run a clean build against Debian unstable, Lintian, AppStream checks and autopkgtest. The [Debian branch](https://github.com/gabriel-moisa/vsar/tree/debian/latest) carries the ITP number in the initial changelog.
5. Produce a signed source upload including the original tarball. Follow [Debian Mentors](https://mentors.debian.net/intro-maintainers/) to request review and sponsorship if needed. The sponsor can upload to Debian for NEW review.
6. After acceptance in Debian unstable, follow the [Ubuntu new package process](https://ubuntu.com/project/docs/how-ubuntu-is-made/processes/new-packages/). Ubuntu normally syncs new packages before Debian Import Freeze. Later syncs require a request and review. Migration and availability on older LTS releases are separate decisions.

## Direct Ubuntu request

If there is a specific reason to package directly for Ubuntu, explain it in a [Launchpad report](https://bugs.launchpad.net/ubuntu/+filebug) tagged `needs-packaging`. Include the source, license and Debian WNPP link where available. Follow the [Ubuntu sponsorship instructions](https://ubuntu.com/project/docs/contributors/uploading/find-a-sponsor/) for a reviewed upload. New packages undergo archive review. A personal package archive (PPA) is an independent distribution channel.
