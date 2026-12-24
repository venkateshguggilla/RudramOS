// RudramOS: the login screen (GDM) shows the RudramOS art instead of GNOME's plain colour.
// GNOME draws no wallpaper there, so this adds one behind the login dialog with the shell's own
// BackgroundManager, the same class that draws the desktop and lock screen wallpapers (it kept
// working when GNOME 51 changed how pictures are loaded). The picture is the "gdm" dconf default
// org/gnome/desktop/background picture-uri. Runs only on the login screen ("session-modes":
// ["gdm"]). If anything fails, GNOME keeps its plain background and login works as usual.
import Clutter from 'gi://Clutter';
import St from 'gi://St';

import * as Background from 'resource:///org/gnome/shell/ui/background.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class LoginBackground extends Extension {
    enable() {
        // The login dialog's own parent, so nothing of it can cover the picture
        const parent = Main.screenShield?._lockDialogGroup ?? Main.layoutManager.screenShieldGroup;
        this._group = new Clutter.Actor({name: 'rudramosLoginBackground', reactive: false});
        parent.insert_child_at_index(this._group, 0);
        this._managers = [];
        Main.layoutManager.connectObject('monitors-changed', () => this._update(), this);
        this._update();
    }

    disable() {
        Main.layoutManager.disconnectObject(this);
        this._clear();
        this._group.destroy();
        this._group = null;
        this._managers = null;
    }

    _clear() {
        for (const manager of this._managers)
            manager.destroy();
        this._managers = [];
        this._group.destroy_all_children();
    }

    _update() {
        this._clear();
        Main.layoutManager.monitors.forEach((monitor, monitorIndex) => {
            const container = new St.Widget({
                x: monitor.x, y: monitor.y, width: monitor.width, height: monitor.height,
                clip_to_allocation: true,
            });
            this._group.add_child(container);
            this._managers.push(new Background.BackgroundManager({container, monitorIndex, controlPosition: false}));
        });
    }
}
