#!/usr/bin/env python3
"""Magnetic window snapping for Exo desktop mode (polled against niri IPC).

Shows a translucent preview of where a floating window will snap when dragged
close to a screen edge/corner or the edge of a neighbouring window, and applies
the real geometry on niri once the window sits in the zone. Disabled entirely
in scrolling/tiling mode.
"""
import json
import os
import re
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")

from gi.repository import Gtk, Gtk4LayerShell, GLib, Gdk

THRESHOLD = 48          # px: distance that triggers a snap
STABLE_POLLS = 2        # polls a window must sit still in a zone before snapping
POLL_MS = 100           # poll interval (ms)
BAR_HEIGHT = 40         # bottom bar height (logical px)

MODE_TILING = "tiling"
MODE_DESKTOP = "desktop"

LOG = open("/tmp/opencode/edge_snap_debug.log", "a", buffering=1)


# (titlebars are now handled by niri's prefer-no-csd setting via mode.kdl)


def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n")


def _niri_config_dir():
    config_path = os.environ.get("NIRI_CONFIG")
    if config_path:
        return os.path.dirname(os.path.abspath(os.path.expanduser(config_path)))
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(xdg, "niri")


def _mode_file():
    niri_dir = _niri_config_dir()
    new_path = os.path.join(niri_dir, "exo", "mode.kdl")
    legacy_path = os.path.join(niri_dir, "exo-mode.kdl")
    if os.path.exists(new_path) or not os.path.exists(legacy_path):
        return new_path
    return legacy_path


def read_mode():
    try:
        with open(_mode_file()) as f:
            content = f.read()
    except OSError:
        return MODE_TILING
    m = re.search(r"open-floating\s+(true|false)", content)
    return MODE_DESKTOP if (m and m.group(1) == "true") else MODE_TILING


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


def monitor_for(outputs, x, y):
    for info in outputs.values():
        lg = info.get("logical") or {}
        ox, oy = lg.get("x", 0), lg.get("y", 0)
        ow, oh = lg.get("width", 0), lg.get("height", 0)
        if ox <= x < ox + ow and oy <= y < oy + oh:
            return lg
    return None


def work_area(output):
    w = int(output.get("width", 0))
    h = int(output.get("height", 0))
    x = int(output.get("x", 0))
    y = int(output.get("y", 0))
    return {"x": x, "y": y, "w": w, "h": max(h - BAR_HEIGHT, 1)}


class SnapTarget:
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


class SnapManager:
    def __init__(self):
        self._preview_win = None
        self._fixed = None
        self._preview_box = None
        self._state = {}

    def _ensure_preview(self):
        if self._preview_win is not None:
            return
        win = Gtk.Window()
        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.TOP)
        for e in (Gtk4LayerShell.Edge.TOP, Gtk4LayerShell.Edge.BOTTOM,
                  Gtk4LayerShell.Edge.LEFT, Gtk4LayerShell.Edge.RIGHT):
            Gtk4LayerShell.set_anchor(win, e, True)
        Gtk4LayerShell.set_exclusive_zone(win, 0)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.NONE)
        Gtk4LayerShell.set_margin(win, Gtk4LayerShell.Edge.TOP, 0)
        Gtk4LayerShell.set_margin(win, Gtk4LayerShell.Edge.BOTTOM, 0)
        Gtk4LayerShell.set_margin(win, Gtk4LayerShell.Edge.LEFT, 0)
        Gtk4LayerShell.set_margin(win, Gtk4LayerShell.Edge.RIGHT, 0)

        css = Gtk.CssProvider()
        css.load_from_data(
            b".snap-preview { background-color: rgba(100,180,255,0.45); "
            b"border: 3px solid rgba(100,180,255,0.95); border-radius: 10px; }"
        )
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self._fixed = Gtk.Fixed()
        self._preview_box = Gtk.Box()
        self._preview_box.add_css_class("snap-preview")
        self._preview_box.set_visible(False)
        self._fixed.put(self._preview_box, 0, 0)
        win.set_child(self._fixed)
        win.set_decorated(False)
        win.set_accept_focus(False)
        win.set_focus_on_click(False)
        win.set_above(True)
        win.present()
        self._preview_win = win
        log("preview window created")

    def _show_preview(self, x, y, w, h):
        self._ensure_preview()
        self._preview_box.set_size_request(max(w, 1), max(h, 1))
        self._fixed.move(self._preview_box, x, y)
        self._preview_box.set_visible(True)
        self._preview_win.present()

    def hide_preview(self):
        if self._preview_box is not None:
            self._preview_box.set_visible(False)

    def _compute_target(self, win, rect, outputs, floating):
        x, y, w, h = rect
        mon = monitor_for(outputs, x + w / 2, y + h / 2)
        if mon is None:
            return None
        wa = work_area(mon)
        cx, cy, cw, ch = wa["x"], wa["y"], wa["w"], wa["h"]

        candidates = []

        def add(tx, ty, tw, th, dist):
            tw = min(tw, cw)
            th = min(th, ch)
            tx = min(max(tx, cx), cx + cw - tw)
            ty = min(max(ty, cy), cy + ch - th)
            if tw > 0 and th > 0:
                candidates.append((SnapTarget(tx, ty, tw, th), dist))

        # Screen edges / corners.
        if abs(x - cx) <= THRESHOLD:
            add(cx, y, w, h, abs(x - cx))
        if abs(x + w - (cx + cw)) <= THRESHOLD:
            add(cx + cw - w, y, w, h, abs(x + w - (cx + cw)))
        if abs(y - cy) <= THRESHOLD:
            add(x, cy, w, h, abs(y - cy))
        if abs(y + h - (cy + ch)) <= THRESHOLD:
            add(x, cy + ch - h, w, h, abs(y + h - (cy + ch)))

        # Neighbouring windows (side-by-side / stacked).
        for other in floating.values():
            if int(other["id"]) == int(win["id"]):
                continue
            ol = other.get("layout") or {}
            opos = ol.get("tile_pos_in_workspace_view")
            osize = ol.get("tile_size") or ol.get("window_size")
            if not opos or not osize:
                continue
            ox2, oy2 = int(opos[0]), int(opos[1])
            ow2, oh2 = int(osize[0]), int(osize[1])

            def vert_overlap():
                return y < oy2 + oh2 and y + h > oy2

            def horiz_overlap():
                return x < ox2 + ow2 and x + w > ox2

            if abs(x - (ox2 + ow2)) <= THRESHOLD and vert_overlap():
                add(ox2 + ow2, y, w, h, abs(x - (ox2 + ow2)))
            if abs(ox2 - (x + w)) <= THRESHOLD and vert_overlap():
                add(ox2 - w, y, w, h, abs(ox2 - (x + w)))
            if abs(y - (oy2 + oh2)) <= THRESHOLD and horiz_overlap():
                add(x, oy2 + oh2, w, h, abs(y - (oy2 + oh2)))
            if abs(oy2 - (y + h)) <= THRESHOLD and horiz_overlap():
                add(x, oy2 - h, w, h, abs(oy2 - (y + h)))

        if not candidates:
            return None
        candidates.sort(key=lambda c: c[1])
        return candidates[0][0]

    def poll(self, mode, windows, outputs):
        if mode == MODE_TILING:
            self._state.clear()
            self.hide_preview()
            return

        floating = {int(w["id"]): w for w in windows if w.get("is_floating")}

        for wid in list(self._state.keys()):
            if wid not in floating:
                del self._state[wid]

        any_preview = False
        for wid, win in floating.items():
            lay = win.get("layout") or {}
            pos = lay.get("tile_pos_in_workspace_view")
            size = lay.get("tile_size") or lay.get("window_size")
            if not pos or not size:
                continue
            rect = (int(pos[0]), int(pos[1]), int(size[0]), int(size[1]))

            st = self._state.get(wid)
            if st is None:
                st = {"rect": rect, "snapped": False, "stable": 0}
                self._state[wid] = st

            last = st["rect"]
            moved = (last[0] != rect[0] or last[1] != rect[1] or
                     last[2] != rect[2] or last[3] != rect[3])
            if moved:
                st["stable"] = 0
                st["snapped"] = False
            else:
                st["stable"] += 1
            st["rect"] = rect

            target = self._compute_target(win, rect, outputs, floating)

            if target and moved:
                self._show_preview(target.x, target.y, target.w, target.h)
                any_preview = True
                log(f"preview wid={wid} target=({target.x},{target.y},{target.w},{target.h}) from={rect}")
            elif target and st["stable"] >= STABLE_POLLS and not st["snapped"]:
                self._apply_snap(win, rect, target)
                st["snapped"] = True
                self.hide_preview()
                log(f"SNAP wid={wid} to=({target.x},{target.y},{target.w},{target.h}) from={rect}")
            else:
                st["rect"] = rect

        if not any_preview:
            self.hide_preview()

    def _apply_snap(self, win, rect, target):
        x, y, w, h = rect
        dx = target.x - x
        dy = target.y - y
        dw = target.w - w
        dh = target.h - h
        wid = win["id"]
        if dx or dy:
            niri_action("move-floating-window", "--id", str(wid),
                        "--x", str(dx), "--y", str(dy))
        if dw:
            niri_action("set-window-width", "--id", str(wid), str(dw))
        if dh:
            niri_action("set-window-height", "--id", str(wid), str(dh))

    def disable(self):
        self._state.clear()
        self.hide_preview()


def _poll(snap, state):
    try:
        mode = read_mode()
        windows = niri_json("windows") or []
        outputs = niri_json("outputs") or {}
        if isinstance(outputs, dict) and not outputs:
            outputs = {}
        if mode != state.get("mode"):
            state["mode"] = mode
            snap.disable()
        snap.poll(mode, windows, outputs)
    except Exception as e:
        log("poll error:", e)
    return True


def main():
    Gtk.init()
    snap = SnapManager()
    state = {"mode": read_mode()}
    GLib.timeout_add(POLL_MS, _poll, snap, state)
    log("daemon started, mode=", state["mode"])
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
