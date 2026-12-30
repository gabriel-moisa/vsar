#!/bin/sh
# Run only on a trusted signing machine after reviewing the release files.
set -eu
[ "$#" -eq 2 ] || { echo "Usage: $0 RELEASE_DIRECTORY SIGNING_FINGERPRINT" >&2; exit 2; }
cd "$1"
key=$2
case "$key" in
    *[!A-F0-9]*|'') echo 'Use a full uppercase signing key fingerprint.' >&2; exit 2 ;;
esac
[ "${#key}" = 40 ] || [ "${#key}" = 64 ] || exit 2
test ! -e VSAR-SHA256SUMS.asc
test ! -e VSAR-RELEASE-KEY.asc
sha256sum --strict -c VSAR-SHA256SUMS
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
gpg --armor --export-options export-minimal --output "$work/public.asc" --export "$key"
test -s "$work/public.asc"
gpg --armor --detach-sign --local-user "$key" --output "$work/signature.asc" VSAR-SHA256SUMS
gpg --homedir "$work" --batch --import "$work/public.asc"
gpg --homedir "$work" --batch --verify "$work/signature.asc" VSAR-SHA256SUMS
install -m644 "$work/public.asc" VSAR-RELEASE-KEY.asc
install -m644 "$work/signature.asc" VSAR-SHA256SUMS.asc
