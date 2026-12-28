from i18n import tr
import os
import re
import stat
import subprocess

from ignis.command_manager import CommandManager

# Default Niri bindings exposed in the Keybinds settings tab.
# Keys are the exact action bodies used in binds.kdl.
ACTION_GROUPS = [
    (
        "binds.group.navigation",
        "explore",
        [
            ("focus-column-left", "Focus column left"),
            ("focus-column-right", "Focus column right"),
            ("focus-window-up", "Focus window up"),
            ("focus-window-down", "Focus window down"),
            ("focus-column-first", "Focus first column"),
            ("focus-column-last", "Focus last column"),
            ("focus-workspace-up", "Focus workspace up"),
            ("focus-workspace-down", "Focus workspace down"),
            ("focus-workspace-previous", "Focus previous workspace"),
            ("focus-monitor-left", "Focus monitor left"),
            ("focus-monitor-right", "Focus monitor right"),
            ("focus-monitor-up", "Focus monitor up"),
            ("focus-monitor-down", "Focus monitor down"),
        ],
    ),
    (
        "binds.group.workspaces",
        "view_week",
        [
            ("focus-workspace 1", "Workspace 1"),
            ("focus-workspace 2", "Workspace 2"),
            ("focus-workspace 3", "Workspace 3"),
            ("focus-workspace 4", "Workspace 4"),
            ("focus-workspace 5", "Workspace 5"),
            ("focus-workspace 6", "Workspace 6"),
            ("focus-workspace 7", "Workspace 7"),
            ("focus-workspace 8", "Workspace 8"),
            ("focus-workspace 9", "Workspace 9"),
            ("move-workspace-up", "Move workspace up"),
            ("move-workspace-down", "Move workspace down"),
        ],
    ),
    (
        "binds.group.movement",
        "open_with",
        [
            ("move-column-left", "Move column left"),
            ("move-column-right", "Move column right"),
            ("move-window-up", "Move window up"),
            ("move-window-down", "Move window down"),
            ("move-column-to-first", "Move column to first"),
            ("move-column-to-last", "Move column to last"),
            ("move-column-to-workspace-up", "Move column to workspace up"),
            ("move-column-to-workspace-down", "Move column to workspace down"),
            ("move-column-to-monitor-left", "Move column to monitor left"),
            ("move-column-to-monitor-right", "Move column to monitor right"),
            ("move-column-to-monitor-up", "Move column to monitor up"),
            ("move-column-to-monitor-down", "Move column to monitor down"),
            ("consume-or-expel-window-left", "Consume or expel window left"),
            ("consume-or-expel-window-right", "Consume or expel window right"),
            ("consume-window-into-column", "Consume window into column"),
            ("expel-window-from-column", "Expel window from column"),
        ],
    ),
    (
        "binds.group.layout",
        "open_in_full",
        [
            ("switch-preset-column-width", "Cycle preset column width"),
            ("switch-preset-window-height", "Cycle preset window height"),
            ("reset-window-height", "Reset window height"),
            ("maximize-column", "Maximize column"),
            ("fullscreen-window", "Fullscreen window"),
            ("center-column", "Center column"),
            ("toggle-column-tabbed-display", "Toggle column tabbed display"),
            ('set-column-width "-10%"', "Decrease column width"),
            ('set-column-width "+10%"', "Increase column width"),
            ('set-window-height "-10%"', "Decrease window height"),
            ('set-window-height "+10%"', "Increase window height"),
            ("toggle-window-floating", "Toggle window floating"),
            ("switch-focus-between-floating-and-tiling", "Switch floating/tiling focus"),
            ("close-window", "Close window"),
            (
                'spawn "ignis" "run-command" "minimize-window"',
                "Minimize window",
            ),
            (
                'spawn "ignis" "run-command" "toggle-window-mode"',
                "Toggle tiling/desktop window mode",
            ),
        ],
    ),
    (
        "binds.group.applications",
        "apps",
        [
            ('spawn "ignis" "toggle-window" "Launcher"', "Application launcher"),
            ('spawn "kitty"', "Terminal"),
            ('spawn "nautilus"', "Files"),
            ('spawn "ignis" "toggle-window" "QuickCenter"', "Quick settings"),
            ('spawn "ignis" "toggle-window" "Settings"', "Exo Settings"),
            ('spawn "ignis" "toggle-window" "PowerMenu"', "Power menu"),
            ("toggle-overview", "Overview"),
            ('switch-layout "next"', "Switch keyboard layout"),
            ("show-hotkey-overlay", "Show hotkey overlay"),
            ('screenshot show-pointer=false', "Screenshot"),
            ('screenshot-screen show-pointer=false', "Screenshot screen"),
            ("screenshot-window", "Screenshot window"),
            (
                'spawn "ignis" "run-command" "recorder-record-screen"',
                "Record screen",
            ),
            (
                'spawn "ignis" "run-command" "recorder-record-portal"',
                "Record screen (portal)",
            ),
        ],
    ),
]

ACTIONS = []
ACTION_LABELS = {}
for _group_name, _group_icon, _items in ACTION_GROUPS:
    for _action, _label in _items:
        ACTIONS.append(_action)
        ACTION_LABELS[_action] = _label

STANDARD_COMBOS = {
    "focus-column-left": "Mod+Left",
    "focus-column-right": "Mod+Right",
    "focus-window-up": "Mod+Up",
    "focus-window-down": "Mod+Down",
    "focus-column-first": "Mod+Home",
    "focus-column-last": "Mod+End",
    "focus-workspace-up": "Mod+Page_Up",
    "focus-workspace-down": "Mod+Page_Down",
    "focus-workspace-previous": "Mod+Tab",
    "focus-monitor-left": "Mod+Shift+Left",
    "focus-monitor-right": "Mod+Shift+Right",
    "focus-monitor-up": "Mod+Shift+Up",
    "focus-monitor-down": "Mod+Shift+Down",
    "focus-workspace 1": "Mod+1",
    "focus-workspace 2": "Mod+2",
    "focus-workspace 3": "Mod+3",
    "focus-workspace 4": "Mod+4",
    "focus-workspace 5": "Mod+5",
    "focus-workspace 6": "Mod+6",
    "focus-workspace 7": "Mod+7",
    "focus-workspace 8": "Mod+8",
    "focus-workspace 9": "Mod+9",
    "move-workspace-up": "Mod+Shift+Page_Up",
    "move-workspace-down": "Mod+Shift+Page_Down",
    "move-column-left": "Mod+Ctrl+Left",
    "move-column-right": "Mod+Ctrl+Right",
    "move-window-up": "Mod+Ctrl+Up",
    "move-window-down": "Mod+Ctrl+Down",
    "move-column-to-first": "Mod+Ctrl+Home",
    "move-column-to-last": "Mod+Ctrl+End",
    "move-column-to-workspace-up": "Mod+Ctrl+Page_Up",
    "move-column-to-workspace-down": "Mod+Ctrl+Page_Down",
    "move-column-to-monitor-left": "Mod+Shift+Ctrl+Left",
    "move-column-to-monitor-right": "Mod+Shift+Ctrl+Right",
    "move-column-to-monitor-up": "Mod+Shift+Ctrl+Up",
    "move-column-to-monitor-down": "Mod+Shift+Ctrl+Down",
    "consume-or-expel-window-left": "Mod+BracketLeft",
    "consume-or-expel-window-right": "Mod+BracketRight",
    "consume-window-into-column": "Mod+Comma",
    "expel-window-from-column": "Mod+Period",
    "switch-preset-column-width": "Mod+R",
    "switch-preset-window-height": "Mod+Shift+R",
    "reset-window-height": "Mod+Ctrl+R",
    "maximize-column": "Mod+F",
    "fullscreen-window": "Mod+Shift+F",
    "center-column": "Mod+C",
    "toggle-column-tabbed-display": "Mod+W",
    'set-column-width "-10%"': "Mod+Minus",
    'set-column-width "+10%"': "Mod+Equal",
    'set-window-height "-10%"': "Mod+Shift+Minus",
    'set-window-height "+10%"': "Mod+Shift+Equal",
    "toggle-window-floating": "Mod+V",
    "switch-focus-between-floating-and-tiling": "Mod+Shift+V",
    "close-window": "Mod+Q",
    'spawn "ignis" "run-command" "minimize-window"': "Mod+M",
    'spawn "ignis" "run-command" "toggle-window-mode"': "Mod+Shift+M",
    'spawn "ignis" "toggle-window" "Launcher"': "Mod+D",
    'spawn "kitty"': "Mod+T",
    'spawn "nautilus"': "Mod+E",
    'spawn "ignis" "toggle-window" "QuickCenter"': "Mod+A",
    'spawn "ignis" "toggle-window" "Settings"': "Mod+I",
    'spawn "ignis" "toggle-window" "PowerMenu"': "Mod+Escape",
    "toggle-overview": "Mod+O",
    'switch-layout "next"': "Mod+Space",
    "show-hotkey-overlay": "Mod+Shift+Slash",
    "screenshot show-pointer=false": "Mod+Shift+S",
    "screenshot-screen show-pointer=false": "Ctrl+Print",
    "screenshot-window": "Alt+Print",
    'spawn "ignis" "run-command" "recorder-record-screen"': "Mod+Shift+Alt+R",
    'spawn "ignis" "run-command" "recorder-record-portal"': "Mod+Alt+R",
}

CTRL_COMBOS = dict(STANDARD_COMBOS)
CTRL_COMBOS.update(
    {
        "focus-column-left": "Ctrl+1",
        "focus-column-right": "Ctrl+2",
        "switch-preset-column-width": "Ctrl+3",
        "maximize-column": "Ctrl+Shift+3",
        "toggle-window-floating": "Ctrl+Shift+4",
    }
)

PRESETS = {
    "standard": {
        "label": "Standard",
        "combos": STANDARD_COMBOS,
        "widths": [0.33333, 0.5, 0.66667],
    },
    "ctrl": {
        "label": "Ctrl",
        "combos": CTRL_COMBOS,
        "widths": [0.33333, 0.66667, 0.99],
    },
}

command_manager = CommandManager.get_default()

BIND_RE = re.compile(
    r"^(?P<indent>\s*)(?P<combo>\S+)(?P<props>(?:\s+[^{}\n]+?)?)\s*"
    r"\{\s*(?P<action>[^{}\n]*?)\s*;?\s*\}\s*(?://.*)?$"
)
INCLUDE_RE = re.compile(
    r'^\s*include\s+(?:optional=(?:true|false)\s+)?"([^"]+)"'
)


def _config_path():
    config_path = os.environ.get("NIRI_CONFIG")
    if config_path:
        return os.path.abspath(os.path.expanduser(config_path))
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(xdg, "niri", "config.kdl")


def _included_files(config_path):
    result = []
    seen = set()

    def walk(path):
        path = os.path.abspath(path)
        if path in seen or not os.path.isfile(path):
            return
        seen.add(path)
        result.append(path)
        try:
            with open(path) as f:
                content = f.read()
        except OSError:
            return
        base = os.path.dirname(path)
        for line in content.splitlines():
            match = INCLUDE_RE.match(line)
            if not match:
                continue
            child = match.group(1)
            child = os.path.expanduser(child)
            if not os.path.isabs(child):
                child = os.path.join(base, child)
            walk(child)

    walk(config_path)
    return result


def _file_has_block(content, name):
    return re.search(r"(?m)^\s*" + re.escape(name) + r"\s*\{", content) is not None


def _find_binds_file():
    config_path = _config_path()
    files = _included_files(config_path)
    candidates = []
    for path in files:
        try:
            with open(path) as f:
                content = f.read()
        except OSError:
            continue
        if path != config_path and _file_has_block(content, "binds"):
            candidates.append(path)
    if candidates:
        return candidates[0]
    # Legacy fallback when binds still live inside config.kdl.
    return config_path


def _find_layout_file():
    config_path = _config_path()
    for path in _included_files(config_path):
        try:
            with open(path) as f:
                content = f.read()
        except OSError:
            continue
        if "preset-column-widths" in content:
            return path
    return None


def _normalize_action(action):
    action = action.strip()
    if action.endswith(";"):
        action = action[:-1]
    return re.sub(r"\s+", " ", action).strip()


def _bind_block_range(lines):
    start = None
    depth = 0
    for idx, line in enumerate(lines):
        code = line.split("//", 1)[0]
        if start is None:
            if re.match(r"^\s*binds\s*\{", code):
                start = idx
                depth = code.count("{") - code.count("}")
                if depth <= 0:
                    return start, idx
            continue
        depth += code.count("{") - code.count("}")
        if depth <= 0:
            return start, idx
    if start is not None:
        return start, len(lines) - 1
    return None


def _parse_entries_lines(lines):
    entries = []
    span = _bind_block_range(lines)
    if not span:
        return entries
    start, end = span
    depth = 0
    for idx in range(start, end + 1):
        line = lines[idx]
        code = line.split("//", 1)[0]
        in_inner = depth == 1
        if idx == start:
            depth += code.count("{") - code.count("}")
            continue
        if in_inner:
            match = BIND_RE.match(line)
            if match:
                action = _normalize_action(match.group("action"))
                if action:
                    entries.append(
                        {
                            "line_idx": idx,
                            "combo": match.group("combo"),
                            "props": match.group("props").strip(),
                            "action": action,
                        }
                    )
        depth += code.count("{") - code.count("}")
        if depth <= 0:
            break
    return entries


def _read_entries(path):
    try:
        with open(path) as f:
            lines = f.read().splitlines(keepends=True)
    except OSError:
        return []
    return _parse_entries_lines(lines)


def _primary_entry(entries, action):
    matches = [entry for entry in entries if entry["action"] == action]
    for entry in matches:
        if "Wheel" not in entry["combo"]:
            return entry
    return matches[0] if matches else None


def _canonical_combo(combo):
    parts = [part for part in combo.split("+") if part]
    if not parts:
        return ""
    key = parts[-1]
    mods = []
    for mod in parts[:-1]:
        if mod in ("Meta", "Super", "Win"):
            mod = "Mod"
        mods.append(mod)
    order = {"Mod": 0, "Ctrl": 1, "Shift": 2, "Alt": 3}
    mods.sort(key=lambda m: order.get(m, 99))
    return "+".join(mods + [key.lower()])


def _conflicts_from_entries(entries):
    groups = {}
    for entry in entries:
        canon = _canonical_combo(entry["combo"])
        groups.setdefault(canon, []).append(entry)
    conflicts = []
    for group in groups.values():
        if len(group) > 1:
            conflicts.append((group[0]["combo"], [e["action"] for e in group]))
    return conflicts


def _replace_action_updates(content, updates):
    lines = content.splitlines(keepends=True)
    span = _bind_block_range(lines)
    if not span:
        new_lines = ["binds {\n"]
        for action, combo in updates.items():
            new_lines.append(f"    {combo} {{ {action}; }}\n")
        new_lines.append("}\n")
        return "".join(new_lines)

    entries = _parse_entries_lines(lines)
    appended = []
    for action, combo in updates.items():
        entry = _primary_entry(entries, action)
        if entry is not None:
            idx = entry["line_idx"]
            line = lines[idx]
            match = BIND_RE.match(line)
            if match:
                start, end = match.span("combo")
                lines[idx] = line[:start] + combo + line[end:]
                entry["combo"] = combo
        else:
            appended.append((combo, action))

    if appended:
        start, end = _bind_block_range(lines)
        closing_idx = end
        new_lines = [f"    {combo} {{ {action}; }}\n" for combo, action in appended]
        lines[closing_idx:closing_idx] = new_lines
    return "".join(lines)


def _write_text(path, content):
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    mode = None
    if os.path.exists(path):
        mode = stat.S_IMODE(os.stat(path).st_mode)
    tmp_path = f"{path}.exo-tmp"
    with open(tmp_path, "w") as f:
        f.write(content)
    if mode is not None:
        os.chmod(tmp_path, mode)
    os.replace(tmp_path, path)


def _validate():
    try:
        result = subprocess.run(
            ["niri", "validate", "-c", _config_path()],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, str(error)
    if result.returncode == 0:
        return True, ""
    message = (result.stderr or result.stdout or "").strip()
    return False, message or tr("binds.validation_failed")


def _reload_niri():
    try:
        subprocess.run(
            ["niri", "msg", "action", "load-config-file"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


def _apply_changes(changes):
    snapshots = {}
    for path, content in changes.items():
        try:
            with open(path) as f:
                snapshots[path] = f.read()
        except OSError:
            snapshots[path] = None
        _write_text(path, content)

    ok, message = _validate()
    if not ok:
        for path, old_content in snapshots.items():
            if old_content is None:
                try:
                    os.remove(path)
                except OSError:
                    pass
            else:
                _write_text(path, old_content)
        return False, message

    _reload_niri()
    return True, ""


def get_action_combos():
    path = _find_binds_file()
    entries = _read_entries(path)
    result = {}
    for action in ACTIONS:
        entry = _primary_entry(entries, action)
        if entry is not None:
            result[action] = entry["combo"]
    return result


def get_conflicts():
    entries = _read_entries(_find_binds_file())
    return _conflicts_from_entries(entries)


def set_action_combo(action, combo):
    combo = combo.strip()
    if not combo:
        return False, tr('binds.empty')

    path = _find_binds_file()
    try:
        with open(path) as f:
            content = f.read()
    except OSError as error:
        return False, tr('binds.read', error=error)

    lines = content.splitlines(keepends=True)
    entries = _parse_entries_lines(lines)
    target = _primary_entry(entries, action)
    canon = _canonical_combo(combo)
    for entry in entries:
        if target is not None and entry["line_idx"] == target["line_idx"]:
            continue
        if _canonical_combo(entry["combo"]) == canon:
            label = ACTION_LABELS.get(entry["action"], entry["action"])
            return (
                False,
                tr("binds.collision", combo=combo, label=label, action=entry["action"]),
            )

    new_content = _replace_action_updates(content, {action: combo})
    new_entries = _parse_entries_lines(new_content.splitlines(keepends=True))
    conflicts = _conflicts_from_entries(new_entries)
    if conflicts:
        conflicts_text = "; ".join(
            f"{c[0]}: {', '.join(c[1])}" for c in conflicts
        )
        return False, tr('binds.conflicts', details=conflicts_text)

    ok, message = _apply_changes({path: new_content})
    if not ok:
        return False, tr('binds.validation', message=message)
    return True, ""


def _update_widths_content(content, widths):
    pattern = re.compile(
        r"(?ms)^([ \t]*)preset-column-widths\s*\{\s*\n.*?^\1\}"
    )

    def repl(match):
        indent = match.group(1)
        inner = indent + "    "
        body = "\n".join(f"{inner}proportion {width}" for width in widths)
        return f"{indent}preset-column-widths {{\n{body}\n{indent}}}"

    return pattern.sub(repl, content, count=1)


def get_column_widths():
    path = _find_layout_file()
    if not path:
        return []
    try:
        with open(path) as f:
            content = f.read()
    except OSError:
        return []
    match = re.search(
        r"(?ms)^[ \t]*preset-column-widths\s*\{\s*\n(.*?)^[ \t]*\}", content
    )
    if not match:
        return []
    widths = []
    for value in re.findall(r"proportion\s+([0-9.]+)", match.group(1)):
        try:
            widths.append(float(value))
        except ValueError:
            pass
    return widths


def detect_preset():
    combos = get_action_combos()
    widths = get_column_widths()
    for name, preset in PRESETS.items():
        if not widths:
            continue
        if len(widths) != len(preset["widths"]):
            continue
        if any(
            abs(a - b) > 0.0001
            for a, b in zip(widths, preset["widths"])
        ):
            continue
        matches = True
        for action, combo in preset["combos"].items():
            current = combos.get(action)
            if current is None:
                continue
            if _canonical_combo(current) != _canonical_combo(combo):
                matches = False
                break
        if matches:
            return name
    return None


def apply_preset(name):
    preset = PRESETS.get(name)
    if preset is None:
        return False, tr('binds.unknown', name=name)

    binds_path = _find_binds_file()
    try:
        with open(binds_path) as f:
            binds_content = f.read()
    except OSError as error:
        return False, tr('binds.read', error=error)

    new_binds = _replace_action_updates(binds_content, preset["combos"])
    new_entries = _parse_entries_lines(new_binds.splitlines(keepends=True))
    conflicts = _conflicts_from_entries(new_entries)
    if conflicts:
        conflicts_text = "; ".join(
            f"{c[0]}: {', '.join(c[1])}" for c in conflicts
        )
        return False, tr('binds.conflicts', details=conflicts_text)

    changes = {binds_path: new_binds}
    layout_path = _find_layout_file()
    if layout_path:
        if layout_path == binds_path:
            layout_content = new_binds
        else:
            try:
                with open(layout_path) as f:
                    layout_content = f.read()
            except OSError:
                layout_content = None
        if layout_content is not None:
            new_layout = _update_widths_content(layout_content, preset["widths"])
            if new_layout != layout_content:
                changes[layout_path] = new_layout

    ok, message = _apply_changes(changes)
    if not ok:
        return False, tr('binds.validation', message=message)
    return True, ""


def _command_apply_preset(name=None):
    if name:
        ok, message = apply_preset(name)
        if not ok:
            print(message)


command_manager.add_command(
    "apply-niri-binds-preset",
    lambda name=None: _command_apply_preset(name),
)
