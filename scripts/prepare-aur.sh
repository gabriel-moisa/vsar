#!/bin/sh
# Produce the two tracked files for the AUR from the tested source archive.
set -eu
cd "$(dirname "$0")/.."
dest=${VSAR_DIST:-"$PWD/dist"}
version=$(sed -n 's/^pkgver=//p' packaging/PKGBUILD.in)
source="$dest/arch/vsar-$version.tar.gz"
test -s "$source" || { echo 'Run ./build-arch.sh --prepare first.' >&2; exit 1; }
digest=$(sha256sum "$source")
mkdir -p "$dest/aur"
# The AUR build must expand these variables when makepkg reads the recipe.
# shellcheck disable=SC2016
sed -e '1c# Maintainer: Gabriel Moisa <36522568+gabriel-moisa@users.noreply.github.com>' \
    -e 's|^source=.*|source=("$url/releases/download/v$pkgver/vsar-$pkgver.tar.gz")|' \
    -e "s/@SHA256@/${digest%% *}/" packaging/PKGBUILD.in >"$dest/aur/PKGBUILD"
cd "$dest/aur"
makepkg --printsrcinfo >.SRCINFO
grep -Fq "source = https://github.com/gabriel-moisa/vsar/releases/download/v$version/vsar-$version.tar.gz" .SRCINFO
printf 'AUR files are in %s\n' "$PWD"
