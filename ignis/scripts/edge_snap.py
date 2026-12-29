#!/usr/bin/env python3
"""Desktop-mode window snapping and titlebars for Exo (polled against niri IPC).

Only active in desktop mode:
  * dragging a floating window to a left/right edge snaps it to half of the
    monitor work area, a corner snaps it to a quarter, and the top edge
    maximizes it;
  * a translucent preview shows the target zone while the window is dragged;
  * dragging a snapped window away restores its size from before the snap;
  * floating windows get a simple titlebar.

Titlebars are drawn by the shell (not by the clients), so they can be shown
and hidden immediately for already open windows when the mode changes.
Tiling/scrolling mode is left untouched.
"""
import json
import os
import re
import subprocess

import cairo
import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("Pango", "1.0")

from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell, Pango

THRESHOLD = 48          # px: distance that triggers a snap
SETTLE_POLLS = 3        # polls to wait after a snap before checking geometry
DRAG_FLUSH_MS = 16      # how often a titlebar drag is sent to niri
POLL_MS = 100           # poll interval (ms)
DRAG_OUT_THRESHOLD = 16  # px a snapped window must move to un-snap
TITLEBAR_HEIGHT = 28

MODE_TILING = "tiling"
MODE_DESKTOP = "desktop"
MINIMIZED_WORKSPACE = "minimized"

BAR_SIZES = {0: 40, 1: 35, 2: 30, 3: 25}

try:
    os.makedirs("/tmp/opencode", exist_ok=True)
    LOG = open("/tmp/opencode/edge_snap_debug.log", "a", buffering=1)
except OSError:
    LOG = open(os.devnull, "w", buffering=1)


def log(*a):
    try:
        LOG.write(" ".join(str(x) for x in a) + "\n")
    except Exception:
        pass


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
        r = subprocess.run(
            ["niri", "msg", "-j", *args],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        return json.loads(r.stdout) if r.returncode == 0 else None
    except Exception:
        return None


def niri_action(*args):
    try:
        subprocess.run(
            ["niri", "msg", "action", *args],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except Exception:
        pass


def move_by(wid, dx, dy):
    dx, dy = int(round(dx)), int(round(dy))
    if dx or dy:
        niri_action(
            "move-floating-window", "--id", str(wid), f"--x={dx:+d}", f"--y={dy:+d}"
        )


def set_size(wid, w, h):
    niri_action("set-window-width", "--id", str(wid), str(max(int(w), 1)))
    niri_action("set-window-height", "--id", str(wid), str(max(int(h), 1)))


def pointer_target(px, py, work):
    """Snap zone for a cursor position (titlebar drag), or None."""
    wx, wy, ww, wh = work["x"], work["y"], work["w"], work["h"]
    left = px <= wx + THRESHOLD
    right = px >= wx + ww - THRESHOLD
    top = py <= wy + THRESHOLD
    bottom = py >= wy + wh - THRESHOLD
    lw, th = ww // 2, wh // 2
    x, w = (wx, lw) if left else (wx + lw, ww - lw)
    if left or right:
        if top:
            return (x, wy, w, th)
        if bottom:
            return (x, wy + th, w, wh - th)
        return (x, wy, w, wh)
    return (wx, wy, ww, wh) if top else None


def _user_settings_path():
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(xdg, "ignis", "user_settings.json")


def panel_insets():
    """Reserved space around a monitor from the Exo bar panels (logical px)."""
    insets = {"top": 0, "bottom": 0, "left": 0, "right": 0}
    data = {}
    try:
        with open(_user_settings_path()) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    interface = data.get("interface") if isinstance(data, dict) else {}
    if not isinstance(interface, dict):
        interface = {}

    def add_bar(bar, default_side):
        if not isinstance(bar, dict):
            bar = {}
        side = bar.get("side") or default_side
        if side not in insets:
            side = default_side
        try:
            density = int(bar.get("density", 0) or 0)
        except (TypeError, ValueError):
            density = 0
        size = BAR_SIZES.get(density, 40)
        # Floating bars keep a 5px margin on the anchored side.
        if bar.get("floating"):
            size += 5
        insets[side] += size

    # The main bar is always created by Exo.
    add_bar(interface.get("bar"), "bottom")
    bar2 = interface.get("bar2")
    if isinstance(bar2, dict) and bar2.get("enabled"):
        add_bar(bar2, "top")
    return insets


def work_area(logical, insets):
    """Work area in monitor-local coordinates."""
    ow = int(logical.get("width", 0))
    oh = int(logical.get("height", 0))
    left = insets.get("left", 0)
    top = insets.get("top", 0)
    right = insets.get("right", 0)
    bottom = insets.get("bottom", 0)
    return {
        "x": left,
        "y": top,
        "w": max(ow - left - right, 1),
        "h": max(oh - top - bottom, 1),
        "ow": ow,
        "oh": oh,
    }


def _window_layout(win):
    lay = win.get("layout") or {}
    pos = lay.get("tile_pos_in_workspace_view")
    size = lay.get("tile_size") or lay.get("window_size")
    if not pos or not size:
        return None
    try:
        return (
            int(round(float(pos[0]))),
            int(round(float(pos[1]))),
            int(round(float(size[0]))),
            int(round(float(size[1]))),
        )
    except (TypeError, ValueError, IndexError):
        return None


def compute_target(rect, work):
    """Return the snap zone (x, y, w, h) for a window rect, or None."""
    x, y, w, h = rect
    wx, wy = work["x"], work["y"]
    ww, wh = work["w"], work["h"]
    if ww <= 1 or wh <= 1:
        return None

    left = x <= wx + THRESHOLD
    right = x + w >= wx + ww - THRESHOLD
    top = y <= wy + THRESHOLD
    bottom = y + h >= wy + wh - THRESHOLD

    if left and right:
        # A window wider than the screen: use the nearest horizontal edge.
        left = abs(x - wx) <= abs((x + w) - (wx + ww))
        right = not left
    if top and bottom:
        top = abs(y - wy) <= abs((y + h) - (wy + wh))
        bottom = not top

    left_w = ww // 2
    right_w = ww - left_w
    right_x = wx + left_w
    top_h = wh // 2
    bottom_h = wh - top_h
    bottom_y = wy + top_h

    if top:
        if left:
            return (wx, wy, left_w, top_h)
        if right:
            return (right_x, wy, right_w, top_h)
        return (wx, wy, ww, wh)  # maximize
    if bottom:
        if left:
            return (wx, bottom_y, left_w, bottom_h)
        if right:
            return (right_x, bottom_y, right_w, bottom_h)
        return None
    if left:
        return (wx, wy, left_w, wh)
    if right:
        return (right_x, wy, right_w, wh)
    return None


class SnapManager:
    def __init__(self):
        self._preview_windows = {}
        self._state = {}
        self._last_outputs = {}
        self._css_installed = False
        self._titlebars = TitlebarManager(self)
        self._insets_cache = None
        self._insets_mtime = None

    # ------------------------------------------------------------------ CSS
    def _install_css(self):
        if self._css_installed:
            return
        display = Gdk.Display.get_default()
        if display is None:
            return
        css = Gtk.CssProvider()
        css.load_from_data(
            b"""
            window.snap-overlay-window { background-color: transparent; }
            .snap-preview {
                background-color: rgba(100, 180, 255, 0.35);
                border: 3px solid rgba(130, 195, 255, 0.95);
                border-radius: 10px;
            }
            window.titlebar-surface { background-color: transparent; }
            .titlebar-box {
                background-color: rgba(28, 28, 30, 0.96);
                border-radius: 6px;
                padding: 0 6px 0 10px;
            }
            .titlebar-title {
                color: #f1f1f1;
                font-size: 12px;
                font-weight: 500;
            }
            button.titlebar-close {
                min-width: 20px;
                min-height: 20px;
                margin: 0;
                padding: 0;
                border: none;
                border-radius: 10px;
                box-shadow: none;
                background-color: rgba(255, 255, 255, 0.08);
                color: #f1f1f1;
            }
            button.titlebar-close:hover {
                background-color: rgba(235, 80, 80, 0.65);
            }
            """
        )
        Gtk.StyleContext.add_provider_for_display(
            display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._css_installed = True

    # -------------------------------------------------------------- monitors
    def _outputs_info(self, outputs):
        self._install_css()
        gdk_monitors = []
        display = Gdk.Display.get_default()
        if display is not None:
            try:
                model = display.get_monitors()
                for i in range(model.get_n_items()):
                    gdk_monitors.append(model.get_item(i))
            except Exception:
                pass

        insets = self._get_insets()
        info = {}
        for name, out in (outputs or {}).items():
            if not isinstance(out, dict):
                continue
            lg = out.get("logical") or {}
            if not lg:
                continue
            monitor = None
            for mon in gdk_monitors:
                try:
                    if mon.get_connector() == name:
                        monitor = mon
                        break
                except Exception:
                    pass
            if monitor is None:
                try:
                    ox, oy = int(lg.get("x", 0)), int(lg.get("y", 0))
                    ow, oh = int(lg.get("width", 0)), int(lg.get("height", 0))
                    for mon in gdk_monitors:
                        g = mon.get_geometry()
                        if g.x == ox and g.y == oy and g.width == ow and g.height == oh:
                            monitor = mon
                            break
                except Exception:
                    pass
            if monitor is None and len(gdk_monitors) == 1:
                monitor = gdk_monitors[0]
            info[name] = {
                "name": name,
                "logical": lg,
                "work": work_area(lg, insets),
                "monitor": monitor,
            }
        return info

    def _get_insets(self):
        path = _user_settings_path()
        try:
            mtime = os.stat(path).st_mtime
        except OSError:
            mtime = None
        if mtime != self._insets_mtime:
            self._insets_mtime = mtime
            self._insets_cache = panel_insets()
        return self._insets_cache or panel_insets()

    def _monitor_for(self, outputs_info, x, y):
        for name, info in outputs_info.items():
            lg = info["logical"]
            ox, oy = int(lg.get("x", 0)), int(lg.get("y", 0))
            ow, oh = int(lg.get("width", 0)), int(lg.get("height", 0))
            if ox <= x < ox + ow and oy <= y < oy + oh:
                return name
        for name, info in outputs_info.items():
            lg = info["logical"]
            ow, oh = int(lg.get("width", 0)), int(lg.get("height", 0))
            if 0 <= x < ow and 0 <= y < oh:
                return name
        return next(iter(outputs_info), None)

    # --------------------------------------------------------------- preview
    def _ensure_preview(self, output_name, output_info):
        existing = self._preview_windows.get(output_name)
        if existing is not None:
            return existing
        self._install_css()
        win = Gtk.Window()
        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_namespace(win, f"exo-snap-preview-{output_name}")
        for e in (
            Gtk4LayerShell.Edge.TOP,
            Gtk4LayerShell.Edge.BOTTOM,
            Gtk4LayerShell.Edge.LEFT,
            Gtk4LayerShell.Edge.RIGHT,
        ):
            Gtk4LayerShell.set_anchor(win, e, True)
        Gtk4LayerShell.set_exclusive_zone(win, -1)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.NONE)
        for e in (
            Gtk4LayerShell.Edge.TOP,
            Gtk4LayerShell.Edge.BOTTOM,
            Gtk4LayerShell.Edge.LEFT,
            Gtk4LayerShell.Edge.RIGHT,
        ):
            Gtk4LayerShell.set_margin(win, e, 0)
        monitor = output_info.get("monitor")
        if monitor is not None:
            try:
                Gtk4LayerShell.set_monitor(win, monitor)
            except Exception:
                pass

        win.set_decorated(False)
        win.set_can_focus(False)
        win.set_focus_on_click(False)
        win.add_css_class("snap-overlay-window")

        fixed = Gtk.Fixed()
        box = Gtk.Box()
        box.add_css_class("snap-preview")
        box.set_visible(False)
        fixed.put(box, 0, 0)
        win.set_child(fixed)

        def _clickthrough(*_args):
            try:
                surface = win.get_surface()
                if surface is not None:
                    surface.set_input_region(cairo.Region())
            except Exception:
                pass

        win.connect("realize", _clickthrough)
        win.connect("map", _clickthrough)
        win.set_visible(False)
        data = {"win": win, "fixed": fixed, "box": box}
        self._preview_windows[output_name] = data
        log("preview window created for", output_name)
        return data

    def _show_preview(self, output_name, output_info, target):
        for name, data in self._preview_windows.items():
            if name != output_name:
                data["box"].set_visible(False)
        data = self._ensure_preview(output_name, output_info)
        x, y, w, h = target
        data["box"].set_size_request(max(int(w), 1), max(int(h), 1))
        data["fixed"].move(data["box"], int(x), int(y))
        data["box"].set_visible(True)
        GLib.idle_add(self._present_preview, data)

    @staticmethod
    def _present_preview(data):
        log("PRESENT preview idle")
        try:
            data["win"].set_visible(True)
            data["win"].present()
            log("PRESENT preview after", data["win"].get_mapped())
        except Exception as e:
            log("PRESENT preview error", repr(e))
        return False

    def show_zone(self, output_name, zone):
        info = self._last_outputs.get(output_name)
        if info:
            self._show_preview(output_name, info, zone)

    def hide_preview(self, destroy=False):
        for data in self._preview_windows.values():
            data["box"].set_visible(False)
            data["win"].set_visible(False)
        if destroy:
            for data in self._preview_windows.values():
                try:
                    data["win"].destroy()
                except Exception:
                    pass
            self._preview_windows.clear()

    # ---------------------------------------------------------------- windows
    def _collect(self, windows, outputs_info, workspaces):
        ws_by_id = {}
        active_ids = set()
        if workspaces is not None:
            for ws in workspaces or []:
                if not isinstance(ws, dict):
                    continue
                ws_id = ws.get("id")
                ws_by_id[ws_id] = ws
                if ws.get("name") == MINIMIZED_WORKSPACE:
                    continue
                if ws.get("is_active"):
                    active_ids.add(ws_id)
        if not active_ids:
            for ws_id, ws in ws_by_id.items():
                if ws.get("name") != MINIMIZED_WORKSPACE:
                    active_ids.add(ws_id)

        infos = []
        for win in windows or []:
            if not isinstance(win, dict):
                continue
            rect = _window_layout(win)
            if rect is None:
                continue
            ws = ws_by_id.get(win.get("workspace_id"))
            if ws is not None:
                if ws.get("name") == MINIMIZED_WORKSPACE:
                    continue
                if workspaces is not None and active_ids and win.get("workspace_id") not in active_ids:
                    continue
                out_name = ws.get("output")
            else:
                out_name = None
            if out_name not in outputs_info:
                out_name = self._monitor_for(outputs_info, rect[0], rect[1])
            if out_name not in outputs_info:
                continue
            out = outputs_info[out_name]
            x, y, w, h = rect
            lg = out["logical"]
            ox, oy = int(lg.get("x", 0)), int(lg.get("y", 0))
            ow, oh = int(lg.get("width", 0)), int(lg.get("height", 0))
            # Positions are output-local view coordinates.
            size = (win.get("layout") or {}).get("window_size") or (w, h)
            infos.append(
                {
                    "id": int(win["id"]),
                    "title": win.get("title") or win.get("app_id") or "Untitled",
                    "app_id": win.get("app_id"),
                    "is_floating": bool(win.get("is_floating")),
                    "rect": (x, y, w, h),
                    "output": out_name,
                    "win_size": (int(size[0]), int(size[1])),
                    "border": (max(w - int(size[0]), 0), max(h - int(size[1]), 0)),
                }
            )
        return infos

    # ------------------------------------------------------------------ snap
    def state_for(self, wid):
        return self._state.setdefault(
            wid, {"restore": None, "snap": None, "settle": 0, "native": False, "rect": None}
        )

    def snap(self, info, zone, restore_size=None):
        """Put window + titlebar into zone."""
        st = self.state_for(info["id"])
        zx, zy, zw, zh = zone
        x, y = info["rect"][:2]
        bx, by = info["border"]
        if st["snap"] is None:
            st["restore"] = restore_size or info["win_size"]
        want = (zx, zy + TITLEBAR_HEIGHT)
        set_size(info["id"], zw - bx, zh - TITLEBAR_HEIGHT - by)
        move_by(info["id"], want[0] - x, want[1] - y)
        st.update(snap=want, settle=SETTLE_POLLS, rect=None)
        log(f"SNAP wid={info['id']} zone={zone} from={info['rect']}")

    def unsnap(self, wid):
        """Restore the pre-snap size. Returns it, or None if not snapped."""
        st = self.state_for(wid)
        size = st["restore"] if st["snap"] is not None else None
        if size:
            set_size(wid, *size)
        st.update(snap=None, restore=None, settle=0, rect=None)
        return size

    def poll(self, mode, windows, outputs, workspaces=None):
        if mode == MODE_TILING:
            self._state.clear()
            self.hide_preview(destroy=True)
            self._titlebars.refresh(mode, [], {})
            return

        outputs_info = self._outputs_info(outputs)
        self._last_outputs = outputs_info
        infos = self._collect(windows, outputs_info, workspaces)
        floating = [i for i in infos if i["is_floating"]]

        alive = {w.get("id") for w in windows}
        for wid in list(self._state):
            if wid not in alive:
                del self._state[wid]

        # While niri itself drags a window (Mod+drag or the app's own header)
        # it stays in the list but has no position. Remember that, and treat
        # the position coming back as the release.
        for win in windows:
            pos = (win.get("layout") or {}).get("tile_pos_in_workspace_view")
            if win.get("is_floating") and win.get("workspace_id") is None and pos is None:
                self.state_for(win["id"])["native"] = True

        for info in floating:
            st = self.state_for(info["id"])
            if self._titlebars.is_dragging(info["id"]):
                continue
            rect = info["rect"]
            x, y, w, h = rect

            if st["native"]:
                st["native"] = False
                work = outputs_info[info["output"]]["work"]
                frame = (x, y - TITLEBAR_HEIGHT, w, h + TITLEBAR_HEIGHT)
                zone = compute_target(frame, work)
                if zone:
                    self.snap(info, zone)
                else:
                    self.unsnap(info["id"])
                continue

            if st["snap"] is None:
                continue
            if st["settle"] > 0:
                st["settle"] -= 1
                if st["settle"] == 0:
                    # Correct the position once, then remember what niri applied.
                    move_by(info["id"], st["snap"][0] - x, st["snap"][1] - y)
                continue
            if st["rect"] is None:
                st["rect"] = rect
            elif rect != st["rect"]:
                # Moved or resized by other means: no longer snapped.
                st.update(snap=None, restore=None, rect=None)

        self._titlebars.refresh(mode, floating, outputs_info)

    def disable(self):
        self._state.clear()
        self.hide_preview(destroy=True)


class TitlebarSurface:
    def __init__(self, manager, wid, output_name, monitor):
        self.manager = manager
        self.wid = wid
        self.output_name = output_name
        self.monitor = monitor
        self._x = None
        self._y = None
        self._w = 0
        self._h = 0
        self._out_w = 1
        self._out_h = 1
        self.info = None
        self.work = None
        self.dragging = False
        self._flush_id = 0
        self._restore_size = None

        win = Gtk.Window()
        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_namespace(win, f"exo-titlebar-{wid}")
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.TOP, True)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.LEFT, True)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.BOTTOM, False)
        Gtk4LayerShell.set_anchor(win, Gtk4LayerShell.Edge.RIGHT, False)
        Gtk4LayerShell.set_exclusive_zone(win, -1)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.NONE)
        if monitor is not None:
            try:
                Gtk4LayerShell.set_monitor(win, monitor)
            except Exception:
                pass
        win.add_css_class("titlebar-surface")

        self._label = Gtk.Label(label="")
        self._label.add_css_class("titlebar-title")
        self._label.set_hexpand(True)
        self._label.set_halign(Gtk.Align.START)
        self._label.set_valign(Gtk.Align.CENTER)
        self._label.set_ellipsize(Pango.EllipsizeMode.END)

        self._close = Gtk.Button()
        self._close.add_css_class("titlebar-close")
        self._close.set_valign(Gtk.Align.CENTER)
        self._close.set_halign(Gtk.Align.END)
        self._close.set_tooltip_text("Close")
        self._close.set_child(Gtk.Label(label="\u2715"))
        self._close.connect("clicked", self._on_close)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.add_css_class("titlebar-box")
        box.append(self._label)
        box.append(self._close)
        self._box = box
        win.set_child(box)

        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        box.add_controller(drag)

        self._win = win

    def _on_drag_begin(self, gesture, start_x, start_y):
        if self.info is None:
            return
        picked = self._box.pick(start_x, start_y, Gtk.PickFlags.DEFAULT)
        if picked is not None and (picked == self._close or picked.is_ancestor(self._close)):
            return
        snap = self.manager.snap_manager
        wid = self.wid
        niri_action("focus-window", "--id", str(wid))
        x, y = self.info["rect"][:2]
        # Cursor in output coordinates. The surface is not moved during the
        # drag, so gesture offsets stay true deltas (no jitter).
        self._pointer = (self._x + start_x, self._y + start_y)
        self._start = (x, y)
        self._sent = [0, 0]
        self._delta = (0, 0)
        self._zone = None
        self._base = (0, 0)
        size = snap.unsnap(wid)
        self._restore_size = size
        if size:
            # Keep the restored window under the cursor.
            ratio = start_x / max(self._w, 1)
            self._base = (self._pointer[0] - ratio * size[0] - x, 0)
        self.dragging = True
        self._win.set_opacity(0.0)
        self._flush_id = GLib.timeout_add(DRAG_FLUSH_MS, self._flush)

    def _on_drag_update(self, _gesture, dx, dy):
        if not self.dragging:
            return
        self._delta = (dx, dy)
        zone = pointer_target(self._pointer[0] + dx, self._pointer[1] + dy, self.work)
        if zone != self._zone:
            self._zone = zone
            snap = self.manager.snap_manager
            if zone:
                snap.show_zone(self.info["output"], zone)
            else:
                snap.hide_preview()

    def _flush(self):
        nx = int(round(self._base[0] + self._delta[0]))
        ny = int(round(self._base[1] + self._delta[1]))
        move_by(self.wid, nx - self._sent[0], ny - self._sent[1])
        self._sent = [nx, ny]
        return True

    def _on_drag_end(self, _gesture, dx, dy):
        if not self.dragging:
            return
        self._on_drag_update(_gesture, dx, dy)
        self._flush()
        GLib.source_remove(self._flush_id)
        self.dragging = False
        snap = self.manager.snap_manager
        snap.hide_preview()
        if self._zone and (dx or dy):
            x = self._start[0] + self._sent[0]
            y = self._start[1] + self._sent[1]
            w, h = self.info["rect"][2:]
            snap.snap(
                {**self.info, "rect": (x, y, w, h)},
                self._zone,
                restore_size=self._restore_size,
            )
        self._restore_size = None
        self._win.set_opacity(1.0)

    def _position(self, x, y):
        if self._x == x and self._y == y:
            return
        self._x = x
        self._y = y
        Gtk4LayerShell.set_margin(self._win, Gtk4LayerShell.Edge.LEFT, int(x))
        Gtk4LayerShell.set_margin(self._win, Gtk4LayerShell.Edge.TOP, int(y))

    def _on_close(self, _button):
        self.manager.close_window(self.wid)

    def update(self, info, work):
        self.info, self.work = info, work
        title = info["title"]
        x, y, w, _h = info["rect"]
        # The bar sits above the window, but never under a top panel.
        y = max(y - TITLEBAR_HEIGHT, work["y"])
        x = max(0, min(x, work["ow"] - 1))
        w = max(1, min(w, work["ow"] - x))
        h = TITLEBAR_HEIGHT
        if self._label.get_label() != title:
            self._label.set_label(title)
        if (w, h) != (self._w, self._h):
            self._w, self._h = w, h
            self._box.set_size_request(w, h)
            self._win.set_default_size(w, h)
        self._position(x, y)

    def present(self):
        self._win.present()


    def destroy(self):
        if self.dragging:
            GLib.source_remove(self._flush_id)
            self.dragging = False
            self.manager.snap_manager.hide_preview()
        try:
            self._win.destroy()
        except Exception:
            pass


class TitlebarManager:
    def __init__(self, snap_manager):
        self.snap_manager = snap_manager
        self._bars = {}

    def is_dragging(self, wid):
        tb = self._bars.get(wid)
        return tb is not None and tb.dragging

    def refresh(self, mode, floating_infos, outputs_info):
        if mode != MODE_DESKTOP:
            self.remove_all()
            return
        active = set()
        log(
            "REFRESH floating", len(floating_infos),
            "outs", list(outputs_info), "bars", len(self._bars),
        )
        for info in floating_infos:
            wid = info["id"]
            out = outputs_info.get(info["output"])
            if out is None:
                log("REFRESH skip wid", wid, "no output", info["output"])
                continue
            out_info = out
            monitor = out_info.get("monitor")
            tb = self._bars.get(wid)
            created = False
            if tb is None or tb.output_name != info["output"]:
                if tb is not None:
                    tb.destroy()
                try:
                    tb = TitlebarSurface(self, wid, info["output"], monitor)
                except Exception as e:
                    log("REFRESH create failed wid", wid, repr(e))
                    continue
                self._bars[wid] = tb
                created = True
                log("REFRESH created wid", wid, "monitor", monitor)
            if not tb.dragging:
                tb.update(info, out_info["work"])
            if created:
                tb.present()
                log("REFRESH presented wid", wid)
            active.add(wid)
        for wid in list(self._bars.keys()):
            if wid not in active:
                self._bars.pop(wid).destroy()

    def _present_if_active(self, tb):
        active = tb in self._bars.values()
        log("PRESENT idle wid", tb.wid, "active", active)
        if active:
            tb.present()
            try:
                w = tb._win.get_width()
                h = tb._win.get_height()
                m = tb._win.get_mapped()
            except Exception as e:
                w = h = m = repr(e)
            log("PRESENT after wid", tb.wid, "size", w, h, "mapped", m)
        return False

    def close_window(self, wid):
        niri_action("close-window", "--id", str(wid))
        tb = self._bars.pop(wid, None)
        if tb is not None:
            tb.destroy()

    def remove_all(self):
        for tb in list(self._bars.values()):
            tb.destroy()
        self._bars.clear()


def _poll(snap, state):
    try:
        mode = read_mode()
        windows = niri_json("windows") or []
        outputs = niri_json("outputs") or {}
        workspaces = niri_json("workspaces") or []
        if not isinstance(outputs, dict):
            outputs = {}
        if mode != state.get("mode"):
            state["mode"] = mode
            snap.disable()
        log("TICK mode", mode, "wins", len(windows), "out", len(outputs), "ws", len(workspaces))
        snap.poll(mode, windows, outputs, workspaces)
    except Exception as e:
        log("poll error:", repr(e))
    return True


def main():
    Gtk.init()
    snap = SnapManager()
    # Warm up the IPC helper before the GTK main loop creates layer surfaces.
    niri_json("outputs")
    state = {"mode": read_mode()}
    GLib.timeout_add(POLL_MS, _poll, snap, state)
    log("daemon started, mode=", state["mode"])
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
