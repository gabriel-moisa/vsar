#!/bin/sh
# Build from a clean staging tree so running from source stays independent.
set -eu
cd "$(dirname "$0")"
for tool in dh dh_python3 dpkg-buildpackage dpkg-parsechangelog; do
    command -v "$tool" >/dev/null || {
        echo "Install dpkg-dev, debhelper and dh-python to build VSAR." >&2
        exit 1
    }
done
version=$(dpkg-parsechangelog -S Version)
upstream=${version%-*}
release=$(dpkg-parsechangelog -S Timestamp)
test "$upstream" = "$(/usr/bin/python3 -B -c 'from vsar import __version__; print(__version__)')"
dest=${VSAR_DIST:-"$PWD/dist"}
mkdir -p "$dest"
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
base="vsar-$upstream"
mkdir "$work/$base"
tar --exclude=__pycache__ --exclude='*.pyc' -cf "$work/source.tar" \
    vsar packaging tests scripts docs LICENSE README.md README.ro.md install.sh build-deb.sh build-arch.sh build-rpm.sh build-flatpak.sh
tar -xf "$work/source.tar" -C "$work/$base"
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$release" \
    -C "$work" -cJf "$work/vsar_${upstream}.orig.tar.xz" "$base"
cp -R debian "$work/$base/"
(
    cd "$work/$base"
    dpkg-buildpackage -F -us -uc "$@"
)
cp "$work"/vsar_* "$dest/"
if [ -f "$work/vsar_${version}_all.deb" ]; then
    bundle="$base-installer"
    mkdir "$work/$bundle"
    cp install.sh "$work/vsar_${version}_all.deb" "$work/$bundle/"
    tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$release" \
        -C "$work" -czf "$dest/$bundle.tar.gz" "$bundle"
fi
printf 'Package available at %s/vsar_%s_all.deb\n' "$dest" "$version"
