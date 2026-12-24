#!/bin/bash
# The user-session half of look-demo.sh: starts the shell, opens apps, takes the screenshots.
set -uo pipefail
cd ~
gsettings set org.gnome.shell welcome-dialog-last-shown-version 999
pcos-look login
head -c 60 ~/.config/gtk-4.0/gtk.css; echo
for k in $(python3 -c "import runpy; print(*runpy.run_path('/usr/bin/pcos-look')['LOOKS']['trishul'])"); do echo "${k##*/} = $(dconf read "$k")"; done
gnome-shell --headless --unsafe-mode --virtual-monitor 1600x900 >"${OUT}/shell.log" 2>&1 &
SHELL_PID=$!

evaljs() { gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell --method org.gnome.Shell.Eval "$1"; }
shot() {
    sleep "${2:-2}"
    gdbus call --session --dest org.gnome.Shell.Screenshot --object-path /org/gnome/Shell/Screenshot \
        --method org.gnome.Shell.Screenshot.Screenshot false false "${OUT}/$1.png"
}

for _ in $(seq 60); do
    evaljs 'Main.layoutManager._startingUp' 2>/dev/null | grep -q "'false'" && break
    kill -0 "${SHELL_PID}" 2>/dev/null || break
    sleep 1
done
export WAYLAND_DISPLAY=wayland-0
evaljs 'Main.overview.hide(); Main.messageTray.bannerBlocked = true; Main.messageTray.getSources().forEach(s => s.destroy())' >/dev/null
evaljs 'JSON.stringify(Main.extensionManager.getUuids().map(u => {const e = Main.extensionManager.lookup(u); return [u, e.state, e.error ?? ""]}).filter(e => e[0].includes("rudramos") || e[2]))'
evaljs 'JSON.stringify([Main.layoutManager.uiGroup.get_children().map(a => a.name), Main.panel._leftBox.width, Main.panel._centerBox.width, Main.panel.height])'
mkdir -p ~/Documents ~/Downloads ~/Music ~/Pictures ~/Videos ~/Projects
shot desktop 2

gsettings set org.gnome.shell favorite-apps "['org.gnome.Nautilus.desktop', 'rudramos-app-store.desktop', 'org.pcos.Control.desktop', 'temp-monitor.desktop', 'pc-cleaner.desktop', 'lan-share.desktop', 'rudramos-phone-screen.desktop', 'org.gnome.Settings.desktop', 'org.gnome.Ptyxis.desktop']"
nautilus ~ >/dev/null 2>&1 &
/usr/bin/pcos-control --page appearance >/dev/null 2>&1 &
sleep 7
evaljs 'const w = global.get_window_actors().map(a => a.meta_window); w.forEach((m, i) => m.move_resize_frame(true, 110 + i * 745, 440, 730, 440)); w.map(m => m.title + " " + m.wm_class).join("; ")'
shot windows 2
evaljs 'Main.panel.statusArea.quickSettings.menu.open()' >/dev/null
shot quick-settings 1
evaljs 'Main.panel.statusArea.quickSettings.menu.close(); Main.panel.statusArea.dateMenu.menu.open()' >/dev/null
shot calendar 1
evaljs 'Main.panel.statusArea.dateMenu.menu.close(); const e = Main.panel._leftBox.get_children().find(c => c.has_style_class_name?.("rudramos-dock-search")); if (e) {e.grab_key_focus(); e.text = "s";} !!e'
shot search 1
evaljs 'global.stage.set_key_focus(null); Main.overview.show()' >/dev/null
shot overview 2
evaljs 'Main.overview._overview.controls.dash.showAppsButton.checked = true' >/dev/null
shot apps 2
evaljs 'Main.overview.hide()' >/dev/null

echo "=== pcos-look"
pcos-look status; pcos-look classic; echo "exit $?"; pcos-look status
# as after a restart: open apps again
pkill -f pcos-control; nautilus -q; sleep 1; nautilus ~ >/dev/null 2>&1 & /usr/bin/pcos-control --page appearance >/dev/null 2>&1 & sleep 5
evaljs 'global.get_window_actors().map(a => a.meta_window).forEach((m, i) => m.move_resize_frame(true, 60 + i * 750, 400, 730, 440))' >/dev/null
shot classic 3
pcos-look trishul; echo "exit $?"; pcos-look status
shot trishul-again 3
gsettings set org.gnome.desktop.interface color-scheme prefer-light
pkill -f pcos-control; nautilus -q; sleep 1; nautilus ~ >/dev/null 2>&1 & /usr/bin/pcos-control --page appearance >/dev/null 2>&1 & sleep 5
evaljs 'global.get_window_actors().map(a => a.meta_window).forEach((m, i) => m.move_resize_frame(true, 110 + i * 745, 440, 730, 440)); Main.panel.statusArea.quickSettings.menu.open()' >/dev/null
shot light 2
kill "${SHELL_PID}"
wait "${SHELL_PID}" 2>/dev/null

# The login screen: same shell, GDM's mode and settings (no GDM behind it, so no user list)
echo "=== login screen"
DCONF_PROFILE=gdm gnome-shell --mode=gdm --headless --unsafe-mode --virtual-monitor 1600x900 >"${OUT}/login.log" 2>&1 &
SHELL_PID=$!
for _ in $(seq 15); do evaljs 'Main.sessionMode.currentMode' 2>/dev/null | grep -q gdm && break; sleep 1; done
sleep 4
evaljs 'JSON.stringify([Main.sessionMode.currentMode, Main.extensionManager.getUuids().filter(u => u.includes("rudramos")).map(u => [u, Main.extensionManager.lookup(u).state, Main.extensionManager.lookup(u).error])])'
# GDM's settings forbid saving screenshots, so ask the shell for the picture directly
evaljs "const f = imports.gi.Gio.File.new_for_path('${OUT}/login.png').create(0, null); const s = new imports.gi.Shell.Screenshot(); s.screenshot(false, f, (o, r) => {s.screenshot_finish(r); f.close(null);}); 1"
sleep 3
kill "${SHELL_PID}"; sleep 1
grep -iE "JS ERROR|rudramos" "${OUT}/login.log" | cut -c1-240 | sort | uniq -c | head
echo "=== shell log"; grep -iE "rudramos|css|JS ERROR|theme|critical" "${OUT}/shell.log" | sort | uniq -c | cut -c1-300 | head -40
echo "..."; tail -15 "${OUT}/shell.log"
