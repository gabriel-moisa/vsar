#!/bin/sh
# The Python sources need no SDK build step. Use a preinstalled GNOME runtime.
set -eu
cd "$(dirname "$0")"
app=io.github.gabriel_moisa.vsar
branch=${VSAR_GNOME_BRANCH:-50}
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' vsar/__init__.py)
dest="${VSAR_DIST:-$PWD/dist}/flatpak"
mkdir -p "$dest"
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
build="$work/build"
flatpak build-init "$build" "$app" org.gnome.Platform org.gnome.Platform "$branch"
# Some versions of install -D replace a directory symlink while creating
# intermediate directories. Stage a real /app and verify what will be exported.
sh packaging/stage.sh "$work" /app
cp -a "$work/app/." "$build/files/"
test -x "$build/files/bin/vsar"
test -f "$build/files/share/applications/$app.desktop"
for module in vsar/*.py vsar/style.css; do
    cmp "$module" "$build/files/share/vsar/$module"
done
flatpak build-finish --command=vsar --share=ipc --share=network \
    --socket=wayland --socket=fallback-x11 --socket=pulseaudio --device=dri \
    --filesystem=xdg-videos:create --talk-name=org.kde.StatusNotifierWatcher "$build"
flatpak build-export "$work/repo" "$build" stable
file="$dest/vsar-$version-$(flatpak --default-arch).flatpak"
flatpak build-bundle --runtime-repo=https://flathub.org/repo/flathub.flatpakrepo \
    "$work/repo" "$file" "$app" stable
printf 'Flatpak bundle available at %s\n' "$file"
