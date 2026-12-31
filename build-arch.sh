#!/bin/sh
# Prepare a self-contained makepkg directory from the current checkout.
set -eu
cd "$(dirname "$0")"
version=$(sed -n 's/^pkgver=//p' packaging/PKGBUILD.in)
grep -Fxq "__version__ = \"$version\"" vsar/__init__.py || {
    echo 'Update pkgver in packaging/PKGBUILD.in first.' >&2
    exit 1
}
dest="${VSAR_DIST:-$PWD/dist}/arch"
mkdir -p "$dest"
archive="$dest/vsar-$version.tar.gz"
tar --sort=name --owner=0 --group=0 --mtime="@${SOURCE_DATE_EPOCH:-0}" \
    --exclude=__pycache__ --exclude='*.pyc' --transform="s,^,vsar-$version/," \
    -czf "$archive" vsar packaging tests scripts docs LICENSE README.md README.ro.md install.sh build-arch.sh build-rpm.sh build-flatpak.sh
digest=$(sha256sum "$archive")
sed "s/@SHA256@/${digest%% *}/" packaging/PKGBUILD.in > "$dest/PKGBUILD"
cd "$dest"
if [ "${1:-}" = --prepare ]; then
    printf 'Ready for makepkg in %s\n' "$PWD"
    exit 0
fi
exec makepkg --cleanbuild --syncdeps --force "$@"
