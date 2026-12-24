#!/bin/bash
# The user-session half of look-demo.sh: starts the shell, opens apps, takes the screenshots.
set -uo pipefail
cd ~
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
evaljs 'Main.overview.hide()'
shot desktop 3
kill "${SHELL_PID}"
wait "${SHELL_PID}" 2>/dev/null
echo "=== shell log"; tail -60 "${OUT}/shell.log"
