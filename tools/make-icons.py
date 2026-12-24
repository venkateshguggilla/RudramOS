#!/usr/bin/env python3
"""The RudramOS icon theme (Trishul look): ember line drawings on black tiles with two cut corners.

Run from the repo root (needs nothing but Python):
    python3 tools/make-icons.py [--sheet FILE.html]

Writes system_files/usr/share/icons/RudramOS. Each drawing is two sets of strokes on a 24 x 24 grid:
the main lines (ember) and the detail (pale). An app icon is found by the name its launcher asks
for (Icon=), so one drawing can serve several names. Anything not drawn here comes from Adwaita.
Brand apps whose own icon is how people find them (Chrome, Discord, Steam, ...) are left alone.
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEME = os.path.join(ROOT, "system_files/usr/share/icons/RudramOS")
EMBER, PALE, GROUND, EDGE = "#ff4a3d", "#ffd9d2", "#120c0d", "#a32a25"

# drawing: (main lines, detail)
DRAW = {
    "files": ("M3 7L5.5 4.5H10L12 7H21V20H3Z", "M3 11H21"),
    "web": ("M12 3a9 9 0 1 0 .01 0ZM3 12H21", "M12 3C8 7 8 17 12 21 16 17 16 7 12 3"),
    "firefox": ("M12 21a8 8 0 0 1-8-8C4 9 6 7.5 6.5 4.5 8.5 5.5 9.3 7 9.4 8.4 11 7.5 11.6 5.5 11.3 3 16 5 20 8.5 20 13a8 8 0 0 1-8 8Z",
                "M12 17.6a3.4 3.4 0 0 1-3.4-3.4C8.6 12.2 10.5 11.6 11 9.8 13.6 10.8 15.4 12.4 15.4 14.2A3.4 3.4 0 0 1 12 17.6Z"),
    "mail": ("M3 6H21V18.5H3Z", "M3 6.5L12 13.5 21 6.5"),
    "terminal": ("M3 4.5H21V19.5H3Z", "M7 9L10.5 12 7 15M12.5 15.5H17"),
    "music": ("M9 18V6L19 4V16M9 18a2.6 2.6 0 1 1-2.6-2.6A2.6 2.6 0 0 1 9 18", "M19 16a2.6 2.6 0 1 1-2.6-2.6A2.6 2.6 0 0 1 19 16"),
    "photos": ("M3 5H21V19H3ZM3 16L9 10.5 14 15.5 16.5 13 21 17", "M16.5 7.4a1.4 1.4 0 1 0 .01 0Z"),
    "store": ("M5 8H19L20 20H4Z", "M8.5 10.5V7.5a3.5 3.5 0 0 1 7 0V10.5"),
    "control": ("M4 7H20M4 12H20M4 17H20", "M9 5V9M15.5 10V14M7 15V19"),
    "settings": ("M12 2.8L14 5.3 17.2 4.7 17.9 7.9 21 9 19.6 12 21 15 17.9 16.1 17.2 19.3 14 18.7 12 21.2 10 18.7 6.8 19.3 6.1 16.1 3 15 4.4 12 3 9 6.1 7.9 6.8 4.7 10 5.3Z",
                 "M12 8.8a3.2 3.2 0 1 0 .01 0Z"),
    "phone": ("M7 2.8H17V21.2H7Z", "M10.5 18.3H13.5"),
    "temp": ("M10 14V5a2 2 0 0 1 4 0V14a4 4 0 1 1-4 0Z", "M12 9V17.5M17.5 6H20M17.5 10H20"),
    "clean": ("M14 3L11 11M6 13C8 10.5 13 10.5 16 13L17.5 21H4.5Z", "M9 17V21M13 17V21"),
    "share": ("M9 3.5H15V8.5H9ZM3 15.5H9V20.5H3ZM15 15.5H21V20.5H15Z", "M12 8.5V12M6 15.5V12H18V15.5"),
    "calculator": ("M5 3H19V21H5Z", "M8 6.5H16M8.2 11.5H8.3M12 11.5H12.1M15.8 11.5H15.9M8.2 16.5H8.3M12 16.5H12.1M15.8 16.5H15.9"),
    "calendar": ("M4 5.5H20V20.5H4ZM8 3V7M16 3V7", "M4 10H20M8 14H12"),
    "clock": ("M12 3a9 9 0 1 0 .01 0Z", "M12 7.5V12L15.5 14"),
    "contacts": ("M4 3.5H20V20.5H4Z", "M12 7a2.6 2.6 0 1 0 .01 0ZM7.5 17C8 13.8 16 13.8 16.5 17"),
    "weather": ("M7 19H17a4 4 0 0 0 .6-7.95A5.8 5.8 0 0 0 6.6 12 3.6 3.6 0 0 0 7 19Z", "M15.5 4.5L16.6 6M20.5 5.2L19 6.8M21.5 9.8H20"),
    "maps": ("M12 21C8 16 6 13 6 9.5a6 6 0 0 1 12 0C18 13 16 16 12 21Z", "M12 7.2a2.3 2.3 0 1 0 .01 0Z"),
    "camera": ("M3 7.5H7.5L9 5H15L16.5 7.5H21V19H3Z", "M12 9.5a3.6 3.6 0 1 0 .01 0Z"),
    "document": ("M6 3H15L19 7V21H6Z", "M15 3V7H19M9 12H16M9 16H14"),
    "edit": ("M5 3H15L19 7V11M5 3V21H11", "M13 21L13.6 17.8 19.5 12 22 14.5 16.2 20.4Z"),
    "disks": ("M3 14L6 5H18L21 14V19.5H3Z", "M3 14H21M17 16.8H17.1M7 16.8H11"),
    "usage": ("M12 3a9 9 0 1 0 .01 0Z", "M12 3V12L18.4 18.4M12 12H21"),
    "monitor": ("M3 4H21V17H3ZM8 21H16", "M5.5 11H8.5L10.5 7 13.5 14 15.5 11H18.5"),
    "logs": ("M4 3.5H20V20.5H4Z", "M7.5 8H8.5M11 8H16.5M7.5 12H8.5M11 12H16.5M7.5 16H8.5M11 16H14"),
    "remote": ("M3 4H21V16H3ZM9 20.5H15", "M9.5 12.5L14.5 7.5M10.5 7.5H14.5V11.5"),
    "fonts": ("M4 20L10.5 4 17 20M6.5 14H14.5", "M18 20V13M18 13H21"),
    "characters": ("M5 20H10V17.5C7.5 16 6 13.5 6 11a6 6 0 0 1 12 0C18 13.5 16.5 16 14 17.5V20H19", "M12 3V5"),
    "extensions": ("M4 8H9V6a2 2 0 0 1 4 0V8H18V12.5H20a2 2 0 0 1 0 4H18V20.5H4Z", "M8 14.3H14"),
    "permissions": ("M12 3L19.5 6V11.5C19.5 16 16.5 19.3 12 21 7.5 19.3 4.5 16 4.5 11.5V6Z", "M8.5 12L11 14.5 15.5 9.5"),
    "warehouse": ("M3 9L12 3.5 21 9V20.5H3Z", "M7.5 20.5V13H16.5V20.5M7.5 16.7H16.5"),
    "video": ("M3 5H21V19H3Z", "M10 9V15L15.5 12Z"),
    "vlc": ("M10.4 4H13.6L18 17H6Z", "M9 9H15M7.6 13H16.4M4 20H20"),
    "code": ("M8 6.5L3 12 8 17.5M16 6.5L21 12 16 17.5", "M13.5 5L10.5 19"),
    "spotify": ("M12 3a9 9 0 1 0 .01 0Z", "M7.5 9.6C11 8.6 14.5 9 17 10.4M8 12.8C11 12 13.6 12.3 15.8 13.5M8.6 15.8C10.8 15.2 13 15.5 14.6 16.4"),
    "writer": ("M6 3H15L19 7V21H6Z", "M9 9.5L10.5 16 12.5 11 14.5 16 16 9.5"),
    "sheet": ("M4 4H20V20H4Z", "M4 9.3H20M4 14.6H20M10 4V20"),
    "slides": ("M3 4H21V15.5H3ZM12 15.5V18M8 21L12 18 16 21", "M8 12V9.5M12 12V7M16 12V10.5"),
    "office": ("M6 3H15L19 7V21H6Z", "M15 3V7H19"),
    "paint": ("M12 3a9 9 0 0 0 0 18C14 21 13.4 18.6 14 17.4 14.8 16 21 17.4 21 12A9 9 0 0 0 12 3Z", "M7.6 12H7.7M9.6 8H9.7M14.4 8H14.5"),
    "record": ("M12 3a9 9 0 1 0 .01 0Z", "M12 8.2a3.8 3.8 0 1 0 .01 0Z"),
    "notes": ("M12 2.8L18.5 8 17 17.5 11 21.2 5.5 14 7.5 6.5Z", "M12 2.8L11 21.2M7.5 6.5L18.5 8"),
    "help": ("M12 3a9 9 0 1 0 .01 0Z", "M9.4 9.4a2.7 2.7 0 1 1 3.9 2.5C12.3 12.4 12 13 12 14M12 17H12.1"),
    "update": ("M4 12a8 8 0 0 1 13.7-5.6L20 8.7M20 12a8 8 0 0 1-13.7 5.6L4 15.3", "M20 4V8.7H15.3M4 20V15.3H8.7"),
    "printer": ("M4 9H20V17H4Z", "M7.5 9V3.5H16.5V9M7.5 14.5H16.5V20.5H7.5Z"),
    "security": ("M5 10.5H19V20.5H5Z", "M8 10.5V7.5a4 4 0 0 1 8 0V10.5M12 14.3V16.7"),
    "bluetooth": ("M7 7.5L17 16.5 12 21V3L17 7.5 7 16.5", ""),
    "display": ("M3 4H21V16.5H3Z", "M9 20.5H15M12 16.5V20.5"),
    "boxes": ("M12 3L20 7.3V16.7L12 21 4 16.7V7.3Z", "M4 7.3L12 11.6 20 7.3M12 11.6V21"),
}

# icon names each drawing answers to
APPS = {
    "files": ["org.gnome.Nautilus", "system-file-manager"],
    "web": ["web-browser", "org.gnome.Epiphany"],
    "firefox": ["org.mozilla.firefox", "firefox"],
    "mail": ["org.mozilla.Thunderbird", "thunderbird", "net.thunderbird.Thunderbird",
             "org.gnome.Geary", "internet-mail"],
    "terminal": ["org.gnome.Ptyxis", "org.gnome.Terminal", "org.gnome.Console", "utilities-terminal", "com.mitchellh.ghostty"],
    "music": ["org.gnome.Music", "org.gnome.Decibels", "io.bassi.Amberol", "org.gnome.Rhythmbox3", "multimedia-audio-player"],
    "photos": ["org.gnome.Loupe", "org.gnome.Photos", "org.gnome.Shotwell"],
    "store": ["system-software-install", "io.github.kolunmi.Bazaar", "org.gnome.Software"],
    "control": ["preferences-system"],
    "settings": ["org.gnome.Settings", "gnome-control-center"],
    "phone": ["rudramos-phone-screen", "org.gnome.Shell.Extensions.GSConnect"],
    "temp": ["temp-monitor"],
    "clean": ["pc-cleaner"],
    "share": ["lan-share"],
    "calculator": ["org.gnome.Calculator", "accessories-calculator"],
    "calendar": ["org.gnome.Calendar", "x-office-calendar"],
    "clock": ["org.gnome.clocks"],
    "contacts": ["org.gnome.Contacts", "x-office-address-book"],
    "weather": ["org.gnome.Weather"],
    "maps": ["org.gnome.Maps"],
    "camera": ["org.gnome.Snapshot", "org.gnome.Cheese"],
    "document": ["org.gnome.Papers", "org.gnome.Evince"],
    "edit": ["org.gnome.TextEditor", "org.gnome.gedit", "accessories-text-editor"],
    "disks": ["org.gnome.DiskUtility", "gnome-disks"],
    "usage": ["org.gnome.baobab", "baobab"],
    "monitor": ["io.missioncenter.MissionCenter", "org.gnome.SystemMonitor", "utilities-system-monitor"],
    "logs": ["org.gnome.Logs"],
    "remote": ["org.gnome.Connections", "org.gnome.Boxes.Remote"],
    "fonts": ["org.gnome.font-viewer"],
    "characters": ["org.gnome.Characters"],
    "extensions": ["org.gnome.Extensions", "org.gnome.Shell.Extensions", "com.mattjakeman.ExtensionManager"],
    "permissions": ["com.github.tchx84.Flatseal"],
    "warehouse": ["io.github.flattool.Warehouse"],
    "video": ["org.gnome.Showtime", "org.gnome.Totem", "multimedia-video-player"],
    "vlc": ["org.videolan.VLC", "vlc"],
    "code": ["com.visualstudio.code", "vscode", "code", "com.vscodium.codium"],
    "spotify": ["com.spotify.Client", "spotify"],
    "writer": ["org.libreoffice.LibreOffice.writer", "libreoffice-writer"],
    "sheet": ["org.libreoffice.LibreOffice.calc", "libreoffice-calc"],
    "slides": ["org.libreoffice.LibreOffice.impress", "libreoffice-impress"],
    "office": ["org.libreoffice.LibreOffice", "libreoffice-startcenter"],
    "paint": ["org.gimp.GIMP", "gimp", "org.gnome.tweaks"],
    "record": ["com.obsproject.Studio"],
    "notes": ["md.obsidian.Obsidian", "obsidian"],
    "help": ["org.gnome.Yelp", "help-browser", "org.gnome.Tour"],
    "update": ["software-update-available", "system-software-update"],
    "printer": ["printer"],
    "security": ["org.gnome.seahorse.Application", "firewall-config"],
    "bluetooth": ["bluetooth"],
    "display": ["video-display"],
    "boxes": ["org.gnome.Boxes", "com.ranfdev.DistroShelf"],
}

# folder name: drawing on its front ("" = plain)
FOLDERS = {
    "folder": "", "folder-open": "", "inode-directory": "", "folder-documents": "document", "folder-download": "down",
    "folder-music": "music", "folder-pictures": "photos", "folder-videos": "video", "folder-publicshare": "contacts",
    "folder-templates": "sheet", "folder-remote": "share", "network-workgroup": "share", "user-home": "home",
    "user-desktop": "display", "user-bookmarks": "star",
}
GLYPH = {**DRAW,
         "down": ("M12 4V15M7 10.5L12 15.5 17 10.5M6 20H18", ""),
         "home": ("M4 11L12 4 20 11M6.5 9.5V20H17.5V9.5", ""),
         "star": ("M12 4L14.4 9.2 20 9.8 15.8 13.6 17 19.2 12 16.3 7 19.2 8.2 13.6 4 9.8 9.6 9.2Z", "")}

LINE = 'fill="none" stroke-linecap="square" stroke-linejoin="miter"'
HEAD = '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 64 64">'


def strokes(name: str, x: float, y: float, scale: float, width: float, main: str, detail: str) -> str:
    a, b = GLYPH[name]
    out = f'<g transform="translate({x} {y}) scale({scale})" {LINE} stroke-width="{width}">'
    out += f'<path d="{a}" stroke="{main}"/>'
    if b:
        out += f'<path d="{b}" stroke="{detail}"/>'
    return out + "</g>"


def app(name: str) -> str:
    return (f'{HEAD}<path d="M15 3H61V49L49 61H3V15Z" fill="{GROUND}" stroke="{EDGE}" stroke-width="2"/>'
            f'{strokes(name, 14, 14, 1.5, 1.7, EMBER, PALE)}</svg>\n')


def folder(glyph: str) -> str:
    front = strokes(glyph, 21.2, 25.4, 0.9, 1.9, PALE, PALE) if glyph else ""
    return (f'{HEAD}<path d="M4 14L10 8H26L32 14H60V30H4Z" fill="#4a1011"/>'
            f'<path d="M4 20H60V49L53 56H4Z" fill="#a3211e"/><path d="M4 20H60" stroke="{EMBER}" stroke-width="2"/>{front}</svg>\n')


def trash(full: bool) -> str:
    paper = f'<path d="M24 16L30 7 37 11 41 16" fill="none" stroke="{PALE}" stroke-width="2.6"/>' if full else ""
    return (f'{HEAD}{paper}<path d="M14 20H50L46 58H18Z" fill="{GROUND}" stroke="{EMBER}" stroke-width="2.6"/>'
            f'<path d="M9 18H55M25 28L26.5 50M39 28L37.5 50" fill="none" stroke="{EMBER}" stroke-width="2.6"/></svg>\n')


INDEX = """[Icon Theme]
Name=RudramOS
Comment=RudramOS Trishul: ember line icons on cut black tiles (tools/make-icons.py)
Inherits=Adwaita,hicolor
Directories=scalable/apps,scalable/places

[scalable/apps]
Context=Applications
Size=128
MinSize=16
MaxSize=512
Type=Scalable

[scalable/places]
Context=Places
Size=128
MinSize=16
MaxSize=512
Type=Scalable
"""


def build() -> dict[str, str]:
    """Path inside the theme -> file content."""
    out = {"index.theme": INDEX}
    for drawing, names in APPS.items():
        for n in names:
            out[f"scalable/apps/{n}.svg"] = app(drawing)
    for n, glyph in FOLDERS.items():
        out[f"scalable/places/{n}.svg"] = folder(glyph)
    out["scalable/places/user-trash.svg"] = trash(False)
    out["scalable/places/user-trash-full.svg"] = trash(True)
    return out


def main() -> None:
    files = build()
    shutil.rmtree(THEME, ignore_errors=True)
    for path, text in files.items():
        full = os.path.join(THEME, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(f"{len(files) - 1} icons, {len(APPS)} app drawings")
    if "--sheet" in sys.argv:
        cells = [(d, app(d)) for d in APPS] + [(n, folder(g)) for n, g in FOLDERS.items()] + [("trash", trash(False)), ("full", trash(True))]
        html = "".join(f"<div>{svg}{n}<br>{svg.replace('128', '32', 2)}</div>" for n, svg in cells)
        with open(sys.argv[sys.argv.index("--sheet") + 1], "w", encoding="utf-8") as f:
            f.write("<body style='background:#3a3032;color:#fff;font:12px sans-serif;display:flex;flex-wrap:wrap;gap:12px;"
                    f"text-align:center'><style>svg:first-child{{width:84px;height:84px;display:block}}</style>{html}")


if __name__ == "__main__":
    main()
