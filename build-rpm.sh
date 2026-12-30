#!/bin/sh
set -eu
cd "$(dirname "$0")"
case ${1:-} in
    fedora) suse=0 ;;
    opensuse) suse=1 ;;
    *) echo "Usage: $0 fedora|opensuse" >&2; exit 2 ;;
esac
version=$(awk '/^Version:/ {print $2}' packaging/vsar.spec)
grep -Fxq "__version__ = \"$version\"" vsar/__init__.py
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
dest="${VSAR_DIST:-$PWD/dist}/rpm/$1"
mkdir -p "$dest" "$work/SOURCES"
tar --sort=name --owner=0 --group=0 --mtime="@${SOURCE_DATE_EPOCH:-0}" \
    --exclude=__pycache__ --exclude='*.pyc' --transform="s,^,vsar-$version/," \
    -czf "$work/SOURCES/vsar-$version.tar.gz" vsar packaging tests docs LICENSE README*.md install.sh build-rpm.sh
rpmbuild -bb --define "_topdir $work" --define "vsar_suse $suse" \
    --define 'suse_version 0' --define '_rpmdir %{_topdir}/RPMS' packaging/vsar.spec
cp "$work"/RPMS/noarch/vsar-*.noarch.rpm "$dest/"
printf 'RPM available in %s\n' "$dest"
