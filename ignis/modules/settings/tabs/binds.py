from i18n import tr
import re

from gi.repository import Gdk, Gtk
from ignis import widgets

from modules.m3components import Button
from modules.settings.widgets import CategoryLabel
from scripts import niri_binds

MODIFIER_KEYS = {
    "Shift_L",
    "Shift_R",
    "Control_L",
    "Control_R",
    "Alt_L",
    "Alt_R",
    "Meta_L",
    "Meta_R",
    "Super_L",
    "Super_R",
    "Hyper_L",
    "Hyper_R",
    "Caps_Lock",
    "Num_Lock",
    "ISO_Level3_Shift",
    "ISO_Level5_Shift",
}

KEY_NAMES = {
    "space": "Space",
    "minus": "Minus",
    "equal": "Equal",
    "comma": "Comma",
    "period": "Period",
    "slash": "Slash",
    "backslash": "Backslash",
    "semicolon": "Semicolon",
    "apostrophe": "Apostrophe",
    "grave": "Grave",
    "bracketleft": "BracketLeft",
    "bracketright": "BracketRight",
    "left": "Left",
    "right": "Right",
    "up": "Up",
    "down": "Down",
    "page_up": "Page_Up",
    "page_down": "Page_Down",
    "home": "Home",
    "end": "End",
    "insert": "Insert",
    "delete": "Delete",
    "backspace": "BackSpace",
    "escape": "Escape",
    "tab": "Tab",
    "return": "Return",
    "print": "Print",
}


def normalize_key_name(name):
    if not name:
        return None
    if name.startswith("dead_"):
        return None
    if name.startswith("XF86"):
        return name
    if len(name) == 1:
        return name.upper() if name.isalpha() else name
    if re.match(r"^[fF]\d+$", name):
        return name.upper()
    if name.lower() in KEY_NAMES:
        return KEY_NAMES[name.lower()]
    if name[0].islower():
        return name[0].upper() + name[1:]
    return name


def ellipsized_label(text, css_classes):
    return widgets.Label(
        label=text,
        css_classes=css_classes,
        halign="fill",
        xalign=0,
        hexpand=True,
        wrap=True,
        wrap_mode="word_char",
        tooltip_text=text,
    )


class BindsTab(widgets.Box):
    def __init__(self):
        super().__init__(
            vertical=True,
            spacing=8,
            css_classes=["settings-body"],
            hexpand=True,
            halign="fill",
            vexpand=True,
        )
        self._rows = {}
        self._combos = {}
        self._capturing_action = None

        self._controller = None
        self.connect("realize", self._on_realize)

        self._build_header()
        self._build_actions()
        self._refresh()

    def _on_realize(self, *_):
        if self._controller is not None:
            return
        controller = Gtk.EventControllerKey.new()
        controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        controller.connect("key-pressed", self._on_key_pressed)
        self.add_controller(controller)
        self._controller = controller

    def _make_info_row(self, title, description, child=None):
        text_box = widgets.Box(
            vertical=True,
            spacing=2,
            hexpand=True,
            halign="fill",
            valign="center",
            css_classes=["bind-row-text"],
            child=[
                ellipsized_label(title, ["settings-row-title"]),
                ellipsized_label(description, ["settings-row-description"]),
            ],
        )
        children = [text_box]
        if child:
            children.extend(child if isinstance(child, list) else [child])
        return widgets.Box(
            css_classes=["settings-row", "bind-row", "bind-info-row"],
            spacing=10,
            hexpand=True,
            halign="fill",
            valign="center",
            child=children,
        )

    def _build_header(self):
        category = widgets.Box(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            hexpand=True,
            halign="fill",
        )
        category.append(CategoryLabel(tr('text.presets'), "keyboard"))

        self.preset_buttons = {}
        presets = [
            ("standard", tr('text.standard')),
            ("ctrl", tr('text.ctrl')),
        ]
        preset_list = []
        for key, label in presets:
            button = Button.button(
                label=label,
                on_click=lambda _, k=key: self._apply_preset(k),
                type="tonal",
                size="xs",
            )
            button.add_css_class("preset-button")
            self.preset_buttons[key] = button
            preset_list.append(button)
        buttons_box = Button.connected_group(
            preset_list, halign="end", hexpand=False
        )
        buttons_box.add_css_class("preset-group")

        category.append(
            self._make_info_row(
                tr('text.keybind_layout'),
                tr('text.standard_uses_exo_s_default_shortcuts_ctrl_moves_navigation_and_window_controls_to_ctrl_1_4_with_column_widths_1_3_2_3_and_0_99'),
                child=[buttons_box],
            )
        )
        category.append(widgets.Separator())
        category.append(
            self._make_info_row(
                tr('text.super_tap'),
                tr('text.requires_keyd_leftmeta_overload_meta_m_d_opens_the_same_application_menu_as_mod_d_super_key_combinations_keep_working'),
            )
        )
        self.append(category)

        self.message_label = widgets.Label(
            label="",
            css_classes=["binds-message"],
            halign="fill",
            xalign=0,
            wrap=True,
            wrap_mode="word_char",
            hexpand=True,
            visible=False,
        )
        self.warning_label = widgets.Label(
            label="",
            css_classes=["binds-message", "error"],
            halign="fill",
            xalign=0,
            wrap=True,
            wrap_mode="word_char",
            hexpand=True,
            visible=False,
        )
        self.append(self.message_label)
        self.append(self.warning_label)

    def _build_actions(self):
        for group_name, icon, items in niri_binds.ACTION_GROUPS:
            category = widgets.Box(
                css_classes=["settings-category"],
                vertical=True,
                spacing=0,
                hexpand=True,
                halign="fill",
            )
            category.append(CategoryLabel(tr(group_name), icon))
            for index, (action, label) in enumerate(items):
                if index > 0:
                    category.append(widgets.Separator())
                category.append(self._make_row(action, label))
            self.append(category)

    def _make_row(self, action, label):
        title_label = ellipsized_label(label, ["settings-row-title"])
        action_label = ellipsized_label(action, ["settings-row-description"])
        text_box = widgets.Box(
            vertical=True,
            spacing=2,
            hexpand=True,
            halign="fill",
            valign="center",
            css_classes=["bind-row-text"],
            child=[title_label, action_label],
        )

        combo_label = widgets.Label(
            label="—",
            css_classes=["bind-combo-label"],
            valign="center",
        )
        combo_chip = widgets.Box(
            css_classes=["bind-combo"],
            valign="center",
            halign="end",
            hexpand=False,
            child=[combo_label],
        )
        row_content = widgets.Box(
            css_classes=["bind-row-content"],
            spacing=10,
            hexpand=True,
            halign="fill",
            valign="center",
            child=[text_box, combo_chip],
        )

        button = widgets.Button(
            child=row_content,
            on_click=lambda _, a=action: self._start_capture(a),
            hexpand=True,
            halign="fill",
            css_classes=["settings-row", "row-button", "bind-row"],
        )
        self._rows[action] = {
            "button": button,
            "chip": combo_chip,
            "label": combo_label,
        }
        return button

    def _show_message(self, text, error=False):
        self.message_label.set_label(text)
        if error:
            self.message_label.add_css_class("error")
        else:
            self.message_label.remove_css_class("error")
        self.message_label.set_visible(bool(text))

    def _update_conflicts(self):
        conflicts = niri_binds.get_conflicts()
        if not conflicts:
            self.warning_label.set_visible(False)
            return
        parts = []
        for combo, actions in conflicts:
            labels = [
                niri_binds.ACTION_LABELS.get(action, action)
                for action in actions
            ]
            parts.append(f"{combo}: {', '.join(labels)}")
        self.warning_label.set_label(
            tr('binds.conflicts', details="; ".join(parts))
        )
        self.warning_label.set_visible(True)

    def _refresh(self):
        self._combos = niri_binds.get_action_combos()
        for action, row in self._rows.items():
            combo = self._combos.get(action)
            row["label"].set_label(combo or "—")
            row["button"].remove_css_class("recording")
            if combo:
                row["chip"].set_tooltip_text(f"{combo} — {action}")
            else:
                row["chip"].set_tooltip_text(action)
        self._update_conflicts()
        active = niri_binds.detect_preset()
        for key, button in self.preset_buttons.items():
            if key == active:
                button.add_css_class("active")
                button.add_css_class("filled")
            else:
                button.remove_css_class("active")
                button.remove_css_class("filled")

    def _cancel_capture(self):
        if self._capturing_action and self._capturing_action in self._rows:
            row = self._rows[self._capturing_action]
            row["button"].remove_css_class("recording")
            combo = self._combos.get(self._capturing_action)
            row["label"].set_label(combo or "—")
        self._capturing_action = None

    def _start_capture(self, action):
        self._cancel_capture()
        self._capturing_action = action
        row = self._rows[action]
        row["label"].set_label(tr('text.press_keys'))
        row["button"].add_css_class("recording")
        row["button"].grab_focus()
        self._show_message(
            tr("binds.capture", action=niri_binds.ACTION_LABELS.get(action, action))
        )

    def _on_key_pressed(self, controller, keyval, keycode, state):
        if not self._capturing_action:
            return False

        key_name = Gdk.keyval_name(keyval)
        if key_name == "Escape":
            self._cancel_capture()
            self._show_message("")
            return True

        if key_name in MODIFIER_KEYS:
            return True

        key = normalize_key_name(key_name)
        if not key:
            return True

        state = int(state)
        mods = []
        if state & int(Gdk.ModifierType.CONTROL_MASK):
            mods.append("Ctrl")
        if state & int(Gdk.ModifierType.SHIFT_MASK):
            mods.append("Shift")
        alt_mask = int(Gdk.ModifierType.ALT_MASK) | int(
            getattr(Gdk.ModifierType, "MOD1_MASK", 0)
        )
        if state & alt_mask:
            mods.append("Alt")
        super_mask = int(Gdk.ModifierType.SUPER_MASK) | int(
            getattr(Gdk.ModifierType, "META_MASK", 0)
        )
        if state & super_mask:
            mods.append("Mod")

        if not mods and not (key.startswith("XF86") or key == "Print"):
            self._show_message(
                tr('text.add_a_modifier_ctrl_shift_alt_or_mod_super'),
                error=True,
            )
            return True

        combo = "+".join(mods + [key])
        action = self._capturing_action
        ok, message = niri_binds.set_action_combo(action, combo)
        if not ok:
            self._show_message(message, error=True)
            return True

        self._capturing_action = None
        self._refresh()
        label = niri_binds.ACTION_LABELS.get(action, action)
        self._show_message(tr("binds.saved", action=label, combo=combo))
        return True

    def _apply_preset(self, name):
        self._cancel_capture()
        ok, message = niri_binds.apply_preset(name)
        if ok:
            self._refresh()
            self._show_message(
                tr("binds.preset", name=niri_binds.PRESETS[name]["label"])
            )
        else:
            self._show_message(message, error=True)
