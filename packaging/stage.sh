#!/bin/sh
# Stage a relocatable private module tree for native packages and Flatpak.
set -eu
dest=$1
prefix=${2:-/usr}
share="$dest$prefix/share"
install -Dm755 packaging/vsar "$dest$prefix/bin/vsar"
if [ "$prefix" != /usr ]; then
    sed -i "s|/usr/share/vsar|$prefix/share/vsar|" "$dest$prefix/bin/vsar"
fi
install -Dm644 vsar/*.py vsar/style.css -t "$share/vsar/vsar"
install -Dm644 packaging/*.desktop -t "$share/applications"
install -Dm644 packaging/*.svg -t "$share/icons/hicolor/scalable/apps"
install -Dm644 packaging/*.metainfo.xml -t "$share/metainfo"
install -Dm644 packaging/vsar.1 -t "$share/man/man1"
install -Dm644 LICENSE -t "$share/licenses/vsar"
install -Dm644 README*.md -t "$share/doc/vsar"
install -Dm644 docs/*.md docs/*.png -t "$share/doc/vsar/docs"
