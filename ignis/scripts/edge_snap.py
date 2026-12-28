#!/usr/bin/env python3
"""Edge-snap for floating windows in niri (Exo desktop mode).

Polls floating window positions; while dragging near an edge shows a translucent
preview (behind windows) of the snap target; on release snaps the window.
Accounts for the bottom bar (work area). Mirrors snap-to-edge in
Windows/KDE/hyprstack-shell.
"""
import json
import subprocess
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gtk, Gtk4LayerShell, GLib, Gdk

THRESHOLD = 50
STABLE_POLLS = 1
POLL_MS = 200
BAR_HEIGHT = 40  # bottom bar

_state = {}  # wid -> dict(pos, stable, snapped, last_target)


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
        self.usable_h = self.H - BAR_HEIGHT

    def do_activate(self):
        win = Gtk.Window(application=self)
        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.BOTTOM)
        for e in (Gtk4LayerShell.Edge.TOP, Gtk4LayerShell.Edge.BOTTOM,
                  Gtk4LayerShell.Edge.LEFT, Gtk4LayerShell.Edge.RIGHT):
            Gtk4LayerShell.set_anchor(win, e, True)
        Gtk4LayerShell.set_exclusive_zone(win, 0)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.NONE)

        css = Gtk.CssProvider()
        css.load_from_data(b".snap-preview { background-color: rgba(255,255,255,0.14); border: 2px solid rgba(255,255,255,0.5); border-radius: 10px; }")
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        css2 = Gtk.CssProvider()
        css2.load_from_data(b"window { background-color: transparent; }")
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css2, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.fixed = Gtk.Fixed()
        self.preview = Gtk.Box()
        self.preview.add_css_class("snap-preview")
        self.preview.set_visible(False)
        self.fixed.put(self.preview, 0, 0)
        win.set_child(self.fixed)
        win.set_decorated(False)
        win.present()
        self.win = win

        GLib.timeout_add(POLL_MS, self.poll)

    def poll(self):
        try:
            wins = niri_json("windows")
            if not isinstance(wins, list):
                return True
            any_show = False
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

                st = _state.get(wid, {})
                last_pos = st.get("pos")
                moved = last_pos is None or abs(last_pos[0] - x) > 50 or abs(last_pos[1] - y) > 50
                stable = 0 if moved else (st.get("stable", 0) + 1)
                snapped = st.get("snapped", False)

                target = None
                if x < THRESHOLD:
                    target = (0, 0, self.half_w, self.usable_h)
                elif x + bw > self.W - THRESHOLD:
                    target = (self.half_w, 0, self.half_w, self.usable_h)
                elif y < THRESHOLD:
                    target = (0, 0, self.W, self.usable_h)

                if target and moved:
                    tx, ty, tw, th = target
                    self.preview.set_size_request(tw, th)
                    self.fixed.move(self.preview, tx, ty)
                    self.preview.set_visible(True)
                    any_show = True
                elif target and stable >= STABLE_POLLS and not snapped:
                    tx, ty, tw, th = target
                    dx = int(tx - x)
                    dy = int(ty - y)
                    niri_action("set-window-width", "--id", str(wid), str(tw))
                    niri_action("set-window-height", "--id", str(wid), str(th))
                    niri_action("move-floating-window", "--id", str(wid),
                                "--x", str(dx), "--y", str(dy))
                    _state[wid] = {"pos": (tx, ty), "stable": 0, "snapped": True, "last_target": target}
                    self.preview.set_visible(False)
                else:
                    if not target:
                        _state[wid] = {"pos": (x, y), "stable": 0, "snapped": False, "last_target": None}
                    else:
                        _state[wid] = {"pos": (x, y), "stable": stable, "snapped": snapped, "last_target": target}

            if not any_show:
                self.preview.set_visible(False)
        except Exception:
            pass
        return True


def main():
    app = SnapApp()
    app.run(None)


if __name__ == "__main__":
    main()
