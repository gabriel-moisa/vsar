#!/bin/sh
# Install or upgrade through a package manager, never start VSAR as root.
set -eu
cd "$(dirname "$0")"
admin() {
    if [ "$(id -u)" -eq 0 ]; then
        exec "$@"
    fi
    exec sudo "$@"
}
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' vsar/__init__.py 2>/dev/null || true)
if [ "${1:-}" = --flatpak ]; then
    if [ -n "$version" ]; then
        file="./dist/flatpak/vsar-$version-$(flatpak --default-arch).flatpak"
        [ -f "$file" ] || ./build-flatpak.sh
    else
        set -- ./vsar-*.flatpak
        [ "$#" -eq 1 ] && [ -f "$1" ] || { echo "Expected one VSAR Flatpak bundle." >&2; exit 1; }
        file=$1
    fi
    set -- install --user --reinstall
    if flatpak info "org.gnome.Platform//${VSAR_GNOME_BRANCH:-50}" >/dev/null 2>&1; then
        set -- "$@" --no-deps --no-related
    fi
    exec flatpak "$@" "$file"
fi
if [ -f /etc/arch-release ] || [ -f /etc/cachyos-release ] ||
   { [ -f /etc/pacman.conf ] && [ ! -f /etc/debian_version ]; }; then
    if [ -n "$version" ] && [ -f "./dist/arch/vsar-$version-1-any.pkg.tar.zst" ]; then
        admin pacman -U "./dist/arch/vsar-$version-1-any.pkg.tar.zst"
    fi
    set -- ./vsar-*-any.pkg.tar.zst
    if [ "$#" -eq 1 ] && [ -f "$1" ]; then
        admin pacman -U "$1"
    fi
    if [ ! -x ./build-arch.sh ]; then
        echo 'Use a VSAR Arch package or a source checkout.' >&2
        exit 1
    fi
    if [ "$(id -u)" -eq 0 ]; then
        echo 'Run ./install.sh as your normal user.' >&2
        exit 1
    fi
    if ! command -v makepkg >/dev/null || ! command -v fakeroot >/dev/null; then
        echo 'Install the build tools with sudo pacman -S --needed base-devel' >&2
        exit 1
    fi
    exec ./build-arch.sh --install
fi
if [ -f /etc/fedora-release ] || command -v zypper >/dev/null; then
    family=fedora
    if command -v zypper >/dev/null; then family=opensuse; fi
    if [ -n "$version" ]; then
        file="./dist/rpm/$family/vsar-$version-1.$family.noarch.rpm"
        [ -f "$file" ] || ./build-rpm.sh "$family"
    else
        set -- ./vsar-*."$family".noarch.rpm
        [ "$#" -eq 1 ] && [ -f "$1" ] || { echo "Expected one VSAR RPM for $family." >&2; exit 1; }
        file=$1
    fi
    if [ "$family" = fedora ]; then admin dnf install "$file"; fi
    admin zypper install "$file"
fi
if [ -f debian/changelog ]; then
    version=$(sed -n '1s/^vsar (\([^)]*\)).*/\1/p' debian/changelog)
    file="./dist/vsar_${version}_all.deb"
    [ -f "$file" ] || ./build-deb.sh
else
    set -- ./vsar_*_all.deb
    if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
        echo "Expected one VSAR .deb beside install.sh." >&2
        exit 1
    fi
    file="$1"
    version=$(dpkg-deb -f "$file" Version)
fi
test "$(dpkg-deb -f "$file" Package)" = vsar
test "$(dpkg-deb -f "$file" Version)" = "$version"
admin apt install "$file"
