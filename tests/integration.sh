#!/bin/bash
# Keep the real desktop, PipeWire server and device monitors out of this test.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    '') module=tests.integration ;;
    --flatpak)
        module=tests.flatpak_capture
        # Locate the installed bundle before redirecting the test home.
        export FLATPAK_USER_DIR="${FLATPAK_USER_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/flatpak}"
        ;;
    *) echo "Usage: $0 [--flatpak]" >&2; exit 2 ;;
esac
d=$(mktemp -d)
cleanup() {
    # The private document portal unmounts asynchronously after D-Bus exits.
    for ((attempt=0; attempt<100; attempt++)); do
        if ! mountpoint -q "$d/doc"; then
            rm -rf --one-file-system -- "$d"
            return
        fi
        sleep 0.05
    done
    echo "The test document portal is still mounted at $d/doc" >&2
    return 1
}
trap cleanup EXIT
export MESA_SHADER_CACHE_DISABLE=true LANGUAGE=en LC_ALL=C.UTF-8 GIO_USE_VFS=local PIPEWIRE_RUNTIME_DIR="$d" XDG_RUNTIME_DIR="$d"
export XDG_CONFIG_HOME="$d/config" XDG_STATE_HOME="$d/state" HOME="$d"
export XDG_DATA_HOME="$d/data" XDG_CACHE_HOME="$d/cache"
mkdir -p "$XDG_CONFIG_HOME" "$HOME/Videos"
printf 'XDG_VIDEOS_DIR="%s"\n' "$HOME/Videos" >"$XDG_CONFIG_HOME/user-dirs.dirs"
export PULSE_SERVER="unix:$d/pulse/native" GSK_RENDERER=cairo GTK_A11Y=none GDK_BACKEND=x11
unset WAYLAND_DISPLAY DISPLAY PIPEWIRE_REMOTE PULSE_COOKIE DBUS_SESSION_BUS_ADDRESS
# The inner shell expands its own process IDs and test module argument.
# shellcheck disable=SC2016
dbus-run-session -- bash -ec '
trap "kill \$(jobs -pr) 2>/dev/null || true; wait" EXIT
pipewire & sleep 0.3
wireplumber -p policy &
pipewire-pulse &
sleep 0.6
gst-launch-1.0 -q videotestsrc is-live=true pattern=ball \
    ! video/x-raw,format=BGRx,width=640,height=360,framerate=30/1 \
    ! pipewiresink mode=provide stream-properties="properties,node.name=vsartest,media.class=Video/Source" &
sleep 0.4
pactl load-module module-null-sink sink_name=vsar_dummy >/dev/null
pactl set-default-sink vsar_dummy
pactl load-module module-remap-source master=vsar_dummy.monitor source_name=vsar_mic >/dev/null
pactl set-default-source vsar_mic
pactl load-module module-null-sink sink_name=second_sink >/dev/null
pactl load-module module-remap-source master=second_sink.monitor source_name=second_mic >/dev/null
pactl set-default-sink vsar_dummy
pactl set-default-source vsar_mic
timeout 120 xvfb-run -a /usr/bin/python3 -W ignore::DeprecationWarning -m "$1"
' -- "$module"
