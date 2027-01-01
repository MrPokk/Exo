from i18n import tr
import json
import os
import re
import subprocess

from ignis.command_manager import CommandManager

MINIMIZED_WORKSPACE = "minimized"
MODE_TILING = "tiling"
MODE_DESKTOP = "desktop"

command_manager = CommandManager.get_default()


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


def _mode_file_content(mode):
    floating = "true" if mode == MODE_DESKTOP else "false"
    # Client-side decorations are always disabled: the shell draws
    # titlebars for floating windows in desktop mode and hides them in
    # tiling mode, including for already open windows.
    return (
        "// Managed by Exo. Toggled by the Window Mode bar widget.\n"
        f"// exo-window-mode: {mode}\n"
        "prefer-no-csd\n"
        "window-rule {\n"
        f"    open-floating {floating}\n"
        "}\n"
    )


class WindowModes:
    def __init__(self):
        self._mode = self._read_mode()
        self._minimized = []
        self._mode_listeners = []
        self._minimized_listeners = []

    @property
    def mode(self):
        return self._mode

    def _run_niri(self, args, as_json=False):
        cmd = ["niri", "msg"]
        if as_json:
            cmd.append("-j")
        cmd.extend(args)
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

        if result.returncode != 0:
            return None

        if as_json:
            try:
                return json.loads(result.stdout)
            except ValueError:
                return None

        return result.stdout

    def _niri_msg(self, args):
        return self._run_niri(args, as_json=True)

    def _niri_action(self, args):
        return self._run_niri(["action", *args])

    def _get_workspaces(self):
        data = self._niri_msg(["workspaces"])
        return data if isinstance(data, list) else None

    def _get_windows(self):
        data = self._niri_msg(["windows"])
        return data if isinstance(data, list) else None

    def _get_outputs(self):
        data = self._niri_msg(["outputs"])
        return data if isinstance(data, dict) else None

    def _is_fullscreen_window(self, window, workspaces, outputs):
        layout = window.get("layout") or {}
        if layout.get("tile_pos_in_workspace_view") is not None:
            return False
        size = layout.get("tile_size") or layout.get("window_size")
        if not size or not outputs:
            return False
        ws = next(
            (w for w in (workspaces or []) if w.get("id") == window.get("workspace_id")),
            None,
        )
        out_name = ws.get("output") if ws else None
        out = outputs.get(out_name) if isinstance(outputs, dict) else None
        logical = (out or {}).get("logical") if isinstance(out, dict) else None
        if not logical:
            return False
        return (
            int(size[0]) >= int(logical.get("width", 0)) - 1
            and int(size[1]) >= int(logical.get("height", 0)) - 1
        )

    def _read_mode(self):
        try:
            with open(_mode_file()) as f:
                content = f.read()
        except OSError:
            return MODE_TILING

        match = re.search(r"open-floating\s+(true|false)", content)
        if match and match.group(1) == "true":
            return MODE_DESKTOP
        return MODE_TILING

    def _write_mode(self, mode):
        path = _mode_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp_path = path + ".tmp"
        with open(tmp_path, "w") as f:
            f.write(_mode_file_content(mode))
        os.replace(tmp_path, path)
        self._niri_action(["load-config-file"])

    def _apply_to_all_workspaces(self, mode):
        workspaces = self._get_workspaces()
        windows = self._get_windows()
        if not windows:
            return
        outputs = self._get_outputs()

        minimized = {
            ws.get("id") for ws in (workspaces or []) if ws.get("name") == MINIMIZED_WORKSPACE
        }

        target_floating = mode == MODE_DESKTOP
        action = "move-window-to-floating" if target_floating else "move-window-to-tiling"

        for window in windows:
            if window.get("workspace_id") in minimized:
                continue
            if bool(window.get("is_floating")) == target_floating:
                continue
            # Do not take fullscreen windows out of fullscreen.
            if self._is_fullscreen_window(window, workspaces, outputs):
                continue
            self._niri_action([action, "--id", str(window["id"])])

    def set_mode(self, mode):
        if mode not in (MODE_TILING, MODE_DESKTOP):
            return

        changed = mode != self._mode
        self._mode = mode
        self._write_mode(mode)
        self._apply_to_all_workspaces(mode)

        if changed:
            for callback in list(self._mode_listeners):
                callback(mode)

    def toggle_mode(self):
        target = MODE_DESKTOP if self._mode == MODE_TILING else MODE_TILING
        self.set_mode(target)

    def _focused_workspace_reference(self, workspaces):
        focused = next((ws for ws in workspaces if ws.get("is_focused")), None)
        if focused and focused.get("name") != MINIMIZED_WORKSPACE:
            return str(focused.get("idx"))

        active = next(
            (
                ws
                for ws in workspaces
                if ws.get("is_active") and ws.get("name") != MINIMIZED_WORKSPACE
            ),
            None,
        )
        if active:
            return str(active.get("idx"))

        fallback = next(
            (ws for ws in workspaces if ws.get("name") != MINIMIZED_WORKSPACE), None
        )
        if fallback:
            return str(fallback.get("idx"))
        return "1"

    def _ensure_minimized_workspace(self, workspaces, windows):
        if any(ws.get("name") == MINIMIZED_WORKSPACE for ws in workspaces):
            return True

        focused_ws = next((ws for ws in workspaces if ws.get("is_focused")), None)
        if not focused_ws:
            return False

        output = focused_ws.get("output")
        occupied = {win.get("workspace_id") for win in windows}
        candidates = [
            ws
            for ws in workspaces
            if ws.get("output") == output
            and ws.get("id") != focused_ws.get("id")
            and ws.get("id") not in occupied
            and not ws.get("name")
        ]
        if not candidates:
            return False

        target = max(candidates, key=lambda ws: ws.get("idx", 0))
        self._niri_action(
            [
                "set-workspace-name",
                "--workspace",
                str(target.get("idx")),
                MINIMIZED_WORKSPACE,
            ]
        )
        return True

    def close_window(self, window_id):
        self._niri_action(["close-window", "--id", str(window_id)])

    def minimize_focused_window(self):
        workspaces = self._get_workspaces()
        windows = self._get_windows()
        if not workspaces or not windows:
            return False

        focused = next((win for win in windows if win.get("is_focused")), None)
        if not focused:
            return False

        minimized_ids = {
            ws.get("id")
            for ws in workspaces
            if ws.get("name") == MINIMIZED_WORKSPACE
        }
        if not minimized_ids:
            if not self._ensure_minimized_workspace(workspaces, windows):
                return False
            workspaces = self._get_workspaces()
            if not workspaces:
                return False
            minimized_ids = {
                ws.get("id")
                for ws in workspaces
                if ws.get("name") == MINIMIZED_WORKSPACE
            }
            if not minimized_ids:
                return False

        if focused.get("workspace_id") in minimized_ids:
            return False

        self._niri_action(
            [
                "move-window-to-workspace",
                "--window-id",
                str(focused["id"]),
                "--focus=false",
                MINIMIZED_WORKSPACE,
            ]
        )
        self.refresh_minimized()
        return True

    def refresh_minimized(self):
        workspaces = self._get_workspaces()
        if workspaces is None:
            return self._minimized

        windows = self._get_windows()
        if windows is None:
            return self._minimized

        minimized_ids = {
            ws.get("id")
            for ws in workspaces
            if ws.get("name") == MINIMIZED_WORKSPACE
        }

        items = []
        for window in windows:
            if window.get("workspace_id") not in minimized_ids:
                continue
            items.append(
                {
                    "id": window.get("id"),
                    "title": window.get("title")
                    or window.get("app_id")
                    or tr('text.untitled_window'),
                    "app_id": window.get("app_id"),
                }
            )

        if not items and any(
            ws.get("name") == MINIMIZED_WORKSPACE for ws in workspaces
        ):
            self._niri_action(["unset-workspace-name", MINIMIZED_WORKSPACE])

        self._set_minimized(items)
        return list(items)

    def refresh_minimized_from_niri(self):
        try:
            from ignis.services.niri import NiriService

            niri = NiriService.get_default()
        except Exception:
            return self._minimized

        if not niri.is_available:
            return self._minimized

        workspaces = niri.workspaces
        windows = niri.windows

        minimized_ids = {
            ws.id for ws in workspaces if ws.name == MINIMIZED_WORKSPACE
        }

        items = []
        for window in windows:
            if window.workspace_id not in minimized_ids:
                continue
            items.append(
                {
                    "id": window.id,
                    "title": window.title
                    or window.app_id
                    or tr('text.untitled_window'),
                    "app_id": window.app_id,
                }
            )

        if not items and any(
            ws.name == MINIMIZED_WORKSPACE for ws in workspaces
        ):
            self._niri_action(["unset-workspace-name", MINIMIZED_WORKSPACE])

        self._set_minimized(items)
        return list(items)

    def _set_minimized(self, items):
        if items != self._minimized:
            self._minimized = items
            for callback in list(self._minimized_listeners):
                callback(list(items))

    def get_minimized_windows(self):
        return list(self._minimized)

    def is_minimized(self, window_id):
        return any(item.get("id") == window_id for item in self._minimized)

    def restore_app_window(self, app_id):
        if not app_id:
            return False
        target = app_id.lower()
        for item in self.refresh_minimized():
            item_id = (item.get("app_id") or "").lower()
            if not item_id:
                continue
            if item_id == target or item_id in target or target in item_id:
                self.restore_window(item["id"])
                return True
        return False

    def restore_window(self, window_id):
        workspaces = self._get_workspaces()
        if not workspaces:
            return

        target = self._focused_workspace_reference(workspaces)
        self._niri_action(
            [
                "move-window-to-workspace",
                "--window-id",
                str(window_id),
                "--focus=false",
                target,
            ]
        )
        if self._mode == MODE_DESKTOP:
            self._niri_action(["move-window-to-floating", "--id", str(window_id)])
        else:
            self._niri_action(["move-window-to-tiling", "--id", str(window_id)])
        self._niri_action(["focus-window", "--id", str(window_id)])
        self.refresh_minimized()

    def add_mode_listener(self, callback):
        self._mode_listeners.append(callback)

    def add_minimized_listener(self, callback):
        self._minimized_listeners.append(callback)


window_modes = WindowModes()

def _toggle_window_mode():
    window_modes.toggle_mode()


def _minimize_window():
    window_modes.minimize_focused_window()


command_manager.add_command("toggle-window-mode", _toggle_window_mode)
command_manager.add_command("minimize-window", _minimize_window)
