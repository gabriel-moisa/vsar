#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x /usr/bin/python3 ]; then
    echo "VSAR requires the Ubuntu python3 package." >&2
    exit 1
fi
exec /usr/bin/python3 -m vsar "$@"
