// RudramOS Trishul look. The styling is in stylesheet.css, all of it under the "rudramos-trishul"
// class, which this puts on the whole shell while the look is on; so switching the look off (or an
// error here) leaves GNOME's own style. This file also draws the ember edge round the active window.
// Runs on the desktop, the lock screen and the login screen.
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const LOOK_CLASS = 'rudramos-trishul';

// A thin frame that follows the focused window. Hidden for maximised, fullscreen and minimised ones.
class FocusFrame {
    constructor() {
        this._window = null;
        this._actor = new St.Widget({style_class: 'rudramos-trishul-focus', reactive: false, visible: false});
        global.window_group.add_child(this._actor);
        global.display.connectObject(
            'notify::focus-window', () => this._follow(global.display.focus_window),
            'restacked', () => this._update(),
            'in-fullscreen-changed', () => this._update(),
            this);
        this._follow(global.display.focus_window);
    }

    destroy() {
        global.display.disconnectObject(this);
        this._window?.disconnectObject(this);
        this._window = null;
        this._actor.destroy();
        this._actor = null;
    }

    _follow(window) {
        this._window?.disconnectObject(this);
        this._window = window;
        window?.connectObject(
            'position-changed', () => this._update(),
            'size-changed', () => this._update(),
            'notify::minimized', () => this._update(),
            'workspace-changed', () => this._update(),
            'unmanaging', () => this._follow(null),
            this);
        this._update();
    }

    _update() {
        const window = this._window;
        const windowActor = window?.get_compositor_private();
        const wanted = windowActor && windowActor.get_parent() === global.window_group &&
            !window.minimized && !window.fullscreen && !window.is_override_redirect() &&
            !(window.maximized_horizontally && window.maximized_vertically);
        this._actor.visible = !!wanted;
        if (!wanted)
            return;
        const rect = window.get_frame_rect();
        this._actor.set_position(rect.x, rect.y);
        this._actor.set_size(rect.width, rect.height);
        global.window_group.set_child_above_sibling(this._actor, windowActor);
    }
}

export default class TrishulExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._settings.connectObject('changed::active', () => this._sync(), this);
        // Locking and unlocking resets the shell's own light/dark choice
        Main.sessionMode.connectObject('updated', () => this._sync(), this);
        this._sync();
    }

    disable() {
        Main.sessionMode.disconnectObject(this);
        this._settings.disconnectObject(this);
        this._settings = null;
        this._setLook(false);
    }

    _sync() {
        this._setLook(this._settings.get_boolean('active'));
    }

    _setLook(on) {
        const ui = Main.layoutManager.uiGroup;
        if (on)
            ui.add_style_class_name(LOOK_CLASS);
        else
            ui.remove_style_class_name(LOOK_CLASS);

        this._setDarkShell(on);

        if (on && !this._frame && !Main.sessionMode.isGreeter)
            this._frame = new FocusFrame();
        else if (!on && this._frame) {
            this._frame.destroy();
            this._frame = null;
        }
    }

    // The islands and menus are black, so the shell keeps its light text also in the light style;
    // app windows still follow the setting. GNOME re-reads this when the colour scheme changes.
    _setDarkShell(on) {
        const mode = Main.sessionMode;
        const wanted = on ? 'force-dark' : this._shellScheme;
        if (!wanted || mode.colorScheme === wanted)
            return;
        this._shellScheme = on ? mode.colorScheme : null;
        mode.colorScheme = wanted;
        St.Settings.get().notify('color-scheme');
    }
}
