Name:           vsar
Version:        0.4.2
%if 0%{?vsar_suse} || 0%{?suse_version}
Release:        1.opensuse
%else
Release:        1.fedora
%endif
Summary:        Record screens, webcams and audio with PipeWire and desktop portals
License:        MIT
URL:            https://github.com/gabriel-moisa/vsar
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
Requires:       /usr/bin/python3
Requires:       python3-gobject
Requires:       pipewire
Requires:       pulseaudio-utils
Requires:       xdg-desktop-portal
Recommends:     /usr/bin/ffmpeg
Recommends:     /usr/bin/ffprobe
Recommends:     /usr/bin/v4l2-ctl
Recommends:     /usr/bin/pkexec
%if 0%{?vsar_suse} || 0%{?suse_version}
Requires:       python3-gobject-cairo
Requires:       typelib-1_0-Gtk-4_0
Requires:       typelib-1_0-GdkPixbuf-2_0
Requires:       typelib-1_0-Gst-1_0
Requires:       gstreamer-plugins-base
Requires:       gstreamer-plugins-good
Requires:       gstreamer-plugins-good-extra
Requires:       gstreamer-plugin-pipewire
Recommends:     typelib-1_0-Dbusmenu-0_4
%else
Requires:       python3-cairo
Requires:       gobject-introspection
Requires:       gtk4
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       pipewire-gstreamer
Recommends:     libdbusmenu
%endif

%description
VSAR captures a screen, window, region or webcam with optional microphone and
system sound. It supports screenshots, scheduled recording and rolling replay.

%prep
%setup -q

%build

%install
sh packaging/stage.sh "%{buildroot}"

%files
%{_bindir}/vsar
%{_datadir}/vsar
%{_datadir}/applications/io.github.gabriel_moisa.vsar.desktop
%{_datadir}/icons/hicolor/scalable/apps/io.github.gabriel_moisa.vsar.svg
%{_datadir}/metainfo/io.github.gabriel_moisa.vsar.metainfo.xml
%{_mandir}/man1/vsar.1*
%doc %{_datadir}/doc/vsar
%license %{_datadir}/licenses/vsar
