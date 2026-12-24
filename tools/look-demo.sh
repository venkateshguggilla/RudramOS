#!/bin/bash
# Screenshots of the RudramOS desktop drawn by the image's own GNOME Shell, headless, for checking
# the look without a PC. Runs as root inside the image (.github/workflows/ui-screenshots.yml) with
# this checkout at /src: its system files are copied over the image's first.
# Usage: look-demo.sh OUT_DIR
set -uo pipefail
OUT="${1:?usage: look-demo.sh OUT_DIR}"
mkdir -p "${OUT}"

echo "=== base values"
for k in "org.gnome.desktop.interface icon-theme" "org.gnome.desktop.interface font-name" \
    "org.gnome.desktop.interface monospace-font-name" "org.gnome.desktop.wm.preferences titlebar-font" \
    "org.gnome.desktop.wm.preferences button-layout" "org.gnome.shell enabled-extensions"; do
    echo "${k} = $(GSETTINGS_BACKEND=memory gsettings get ${k} 2>&1)"
done
cat /etc/dconf/db/distro.d/zz8-*
echo "=== blur / dock overrides"
grep -rn -A25 -iE "blur-my-shell|dash-to-dock" /usr/share/glib-2.0/schemas/*.override /etc/dconf/db/distro.d/ 2>/dev/null | cut -c1-200 | head -60
echo "=== app icons"
grep -hE "^Icon=" /usr/share/applications/*.desktop | sort -u | tr '\n' ' '
echo; ls /usr/share/flatpak/preinstall.d; cat /usr/share/flatpak/preinstall.d/* | grep "^\["
rpm -q gnome-shell mutter gtk4 libadwaita

cp -a /src/system_files/. /
chmod 0755 /usr/bin/pcos-* /usr/libexec/pcos/* 2>/dev/null
for d in /usr/share/gnome-shell/extensions/rudramos-*/schemas; do [[ -d "${d}" ]] && glib-compile-schemas --strict "${d}"; done
fc-cache -f
# As build.sh does
python3 /src/build_files/gnome-list-add.py /etc/dconf/db/distro.d/zz8-rudramos-extensions enabled-extensions \
    gsconnect@andyholmes.github.io rudramos-dock-search@rudramos rudramos-trishul@rudramos >/dev/null
dconf update

chmod 1777 /tmp
mkdir -p /var/home
useradd -m demo
command -v dbus-run-session >/dev/null || dnf5 install -y -q dbus-daemon >/dev/null  # not in Fedora 45's base
export XDG_RUNTIME_DIR=/run/user/$(id -u demo)
mkdir -p "${XDG_RUNTIME_DIR}" /run/dbus
chown demo: "${XDG_RUNTIME_DIR}" "${OUT}"
chmod 0700 "${XDG_RUNTIME_DIR}"
pgrep -x dbus-broker-lau >/dev/null || dbus-daemon --system --fork 2>/dev/null || true
runuser -u demo -- env HOME=/home/demo XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR}" OUT="${OUT}" XDG_SESSION_TYPE=wayland \
    XDG_CURRENT_DESKTOP=GNOME LIBGL_ALWAYS_SOFTWARE=1 TZ=Asia/Kolkata dbus-run-session -- bash /src/tools/look-session.sh >/tmp/session.log 2>&1
grep -vE "^dbus-daemon|^$|WARNING|CRITICAL|\*\* Message|goa-daemon|Gdk-Message|SpiRegistry" /tmp/session.log
exit 0
