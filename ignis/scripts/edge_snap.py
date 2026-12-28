#!/usr/bin/env python3
"""Edge-snap for floating windows in niri (Exo desktop mode).

Polls floating window positions; when a window is dragged close to an edge,
shows a translucent preview of the snap target and then snaps the window.
Mirrors the snap-to-edge behaviour found in Windows/KDE/hyprstack-shell.
"""
import json
import subprocess
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gtk, Gtk4LayerShell, GLib, Gdk

THRESHOLD = 40
POLL_MS = 300

_state = {}


def niri_json(*args):
    try:
        r = subprocess.run(["niri", "msg", "-j", *args],
                           capture_output=True, text=True, timeout=2)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except Exception:
        return None


def niri_action(*args):
    try:
        subprocess.run(["niri", "msg", "action", *args],
                       capture_output=True, text=True, timeout=2)
    except Exception:
        pass


def screen_size():
    outs = niri_json("outputs")
    if isinstance(outs, dict):
        for info in outs.values():
            if isinstance(info, dict) and info.get("logical"):
                size = info["logical"].get("size")
                if size:
                    return int(size[0]), int(size[1])
    return (1920, 1080)


class SnapApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="com.exo.edgesnap")
        self.W, self.H = screen_size()
        self.half_w = self.W // 2
        self.half_h = self.H // 2
        self.target = None  # (x, y, w, h) or None

    def do_activate(self):
        win = Gtk.Window(application=self)
        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.TOP, True)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.BOTTOM, True)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.LEFT, True)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.RIGHT, True)
        Gtk4LayerShell.set_exclusive_zone(win, 0)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.NONE)

        css = Gtk.CssProvider()
        css.load_from_data(b".snap-preview { background-color: rgba(255,255,255,0.12); border: 2px solid rgba(255,255,255,0.45); border-radius: 10px; }")
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.fixed = Gtk.Fixed()
        self.preview = Gtk.Box()
        self.preview.add_css_class("snap-preview")
        self.preview.set_visible(False)
        self.fixed.put(self.preview, 0, 0)
        win.set_child(self.fixed)

        # transparent window
        win.set_decorated(False)
        win.add_css_class("transparent-window")
        css2 = Gtk.CssProvider()
        css2.load_from_data(b"window, .transparent-window { background-color: transparent; }")
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css2, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        win.present()
        self.win = win
        self.fixed_ref = self.fixed
        self.preview_ref = self.preview

        GLib.timeout_add(POLL_MS, self.poll)

    def poll(self):
        try:
            wins = niri_json("windows")
            if isinstance(wins, list):
                for w in wins:
                    if not w.get("is_floating"):
                        continue
                    wid = w["id"]
                    lay = w.get("layout") or {}
                    pos = lay.get("tile_pos_in_workspace_view")
                    size = lay.get("tile_size")
                    if not pos or not size:
                        continue
                    x, y = float(pos[0]), float(pos[1])
                    bw, bh = float(size[0]), float(size[1])
                    last = _state.get(wid)
                    moved = last is None or abs(last[0] - x) > 2 or abs(last[1] - y) > 2

                    target = None
                    if moved and x < THRESHOLD:
                        target = (0, 0, self.half_w, self.H)
                    elif moved and x + bw > self.W - THRESHOLD:
                        target = (self.half_w, 0, self.half_w, self.H)
                    elif moved and y < THRESHOLD:
                        target = (0, 0, self.W, self.H)

                    if target:
                        tx, ty, tw, th = target
                        self.preview.set_size_request(tw, th)
                        self.fixed.move(self.preview, tx, ty)
                        self.preview.set_visible(True)
                        dx = int(tx - x)
                        dy = int(ty - y)
                        niri_action("set-window-width", "--id", str(wid), str(tw))
                        niri_action("set-window-height", "--id", str(wid), str(th))
                        niri_action("move-floating-window", "--id", str(wid),
                                    "--x", str(dx), "--y", str(dy))
                        _state[wid] = (tx, ty, tw, th)
                    else:
                        self.preview.set_visible(False)
                        _state[wid] = (x, y, bw, bh)
        except Exception:
            pass
        return True


def main():
    app = SnapApp()
    app.run(None)


if __name__ == "__main__":
    main()
