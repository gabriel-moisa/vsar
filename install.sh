#!/bin/sh
# The application never needs root. Only APT performs the installation.
set -eu
cd "$(dirname "$0")"
package="vsar_0.1.0-1~local1_all.deb"
if [ -f "./$package" ]; then
    file="./$package"
elif [ -f "./vsar_0.1.0-1.local1_all.deb" ]; then
    file="./vsar_0.1.0-1.local1_all.deb"
elif [ -f "./dist/$package" ]; then
    file="./dist/$package"
else
    echo "Missing $package. Download it or run ./build-deb.sh." >&2
    exit 1
fi
test "$(dpkg-deb -f "$file" Package)" = vsar
if [ "$(id -u)" -eq 0 ]; then
    exec apt install "$file"
fi
exec sudo apt install "$file"
