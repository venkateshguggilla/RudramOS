# Trishul look Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Make Trishul the default RudramOS look, switchable to Classic per user.

**Architecture:** One GNOME Shell extension styles the panel, dock and focused window. dconf defaults
select it; `pcos-look` switches a user's settings. Icons are generated SVGs in a theme that inherits Adwaita.

**Tech Stack:** GJS (GNOME Shell 50), St CSS, GTK 4 CSS, Python 3, dconf, GitHub Actions + podman.

**Spec:** docs/superpowers/specs/2026-12-24-trishul-look-design.md

## Global Constraints
- Plain GNOME is the fallback for every part; nothing may stop login.
- Never overwrite a value the user chose, or a `gtk.css` RudramOS didn't write.
- Dock icons 36 px; focus frame 2 px; ember `#ff3b30`; ground `#0d0a0b`; font Rajdhani (OFL).
- Work stays on branch `trishul-look` until the user has seen screenshots.

## Review Focus
- User picked their own wallpaper / font / icon theme: switching leaves it alone (Task 3).
- `gtk.css` is a symlink or hand-written: untouched (Task 3).
- dconf or flatpak missing or failing: `pcos-look` reports it and login continues (Task 3).
- Dash to Dock off or moved back to the bottom: the search box follows (Task 2).
- Maximised, fullscreen and closed windows: no stray red frame (Task 2).

### Task 1: See the real shell
**Files:** `tools/look-demo.sh`, `.github/workflows/ui-screenshots.yml`
**Produces:** PNGs of a headless GNOME Shell of the image with this branch's files copied over it.
- [ ] Shell starts headless in the container and one screenshot is saved
- [ ] The log prints the base values Classic must restore (icon theme, font, blur, dock)

### Task 2: Shell
**Files:** `extensions/rudramos-trishul@rudramos/{metadata.json,extension.js,stylesheet.css,*.svg,schemas/}`, `extensions/rudramos-dock-search@rudramos/extension.js`
**Produces:** setting `/org/gnome/shell/extensions/rudramos-trishul/active` (b, default true), applied live.
- [ ] Islands, dock, menus and focus frame; everything undone when `active` is false
- [ ] Search box in the left island when the dock is vertical
- [ ] Also on the lock and login screens
- [ ] Screenshots: desktop, windows, menu, overview; no extension errors in the log

### Task 3: `pcos-look`
**Files:** `system_files/usr/bin/pcos-look`, `system_files/usr/share/pcos/looks/trishul/gtk.css`, `tests/test_look.py`, autostart entry, dconf defaults
**Produces:** `pcos-look trishul|classic|status|login`; `status` prints `trishul`, `classic` or `custom`
- [ ] Tests first (fake `dconf`): switch both ways, custom values kept, foreign / symlinked gtk.css kept, failures reported with exit 1
- [ ] Implement until they pass

### Task 4: Icons and font
**Files:** `tools/make-icons.py`, `system_files/usr/share/icons/RudramOS/`, `system_files/usr/share/fonts/rajdhani/`, `tests/test_icons.py`
- [ ] Tests: every SVG parses, `index.theme` lists each folder, own apps and standard folders covered
- [ ] Generate, look at a contact sheet, fix, commit

### Task 5: Appearance page and build
**Files:** `pcos_control/app.py`, `status.py`, `build_files/build.sh`, `README.md`, `docs/USER_GUIDE.md`, `docs/ROADMAP.md`
- [ ] Page with both looks; screenshots of the page
- [ ] Build checks: extension files, compiled schema, icon cache, font installed
- [ ] Full tests, screenshots of both looks, then show the user before merging
