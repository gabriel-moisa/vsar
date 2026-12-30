#!/bin/bash
# Keep the real desktop, PipeWire server and device monitors out of this test.
set -eu
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
export MESA_SHADER_CACHE_DISABLE=true LANGUAGE=en LC_ALL=C.UTF-8 GIO_USE_VFS=local PIPEWIRE_RUNTIME_DIR="$d" XDG_RUNTIME_DIR="$d"
export XDG_CONFIG_HOME="$d/config" XDG_STATE_HOME="$d/state" HOME="$d"
export PULSE_SERVER="unix:$d/pulse/native" GSK_RENDERER=cairo GTK_A11Y=none GDK_BACKEND=x11
unset WAYLAND_DISPLAY DISPLAY PIPEWIRE_REMOTE PULSE_COOKIE DBUS_SESSION_BUS_ADDRESS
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
timeout 120 xvfb-run -a /usr/bin/python3 -W ignore::DeprecationWarning -m tests.integration
'
