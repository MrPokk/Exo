from i18n import tr
from ignis import widgets, utils
from ignis.menu_model import IgnisMenuModel, IgnisMenuItem
from ignis.services.niri import NiriService
from scripts import window_modes
from user_settings import user_settings


class WindowMode:
    def __init__(self):
        self.toggle_icon = widgets.Label(
            label="grid_view",
            css_classes=["m3-icon", "window-mode-icon"],
            halign="center",
            valign="center",
        )
        self.toggle_button = widgets.Button(
            child=self.toggle_icon,
            css_classes=["window-mode-button"],
            on_click=lambda _: window_modes.toggle_mode(),
        )

        self.container = widgets.Box(
            css_classes=["window-mode"],
            spacing=2,
            child=[self.toggle_button],
        )

        window_modes.add_mode_listener(self.update_mode)
        self.update_mode(window_modes.mode)
        self.update_layout()

    def update_mode(self, mode):
        if mode == "desktop":
            self.toggle_icon.set_label("desktop_windows")
            self.toggle_button.set_tooltip_text(
                tr('text.desktop_mode_all_windows_float_mod_shift_m')
            )
            self.toggle_button.add_css_class("active")
        else:
            self.toggle_icon.set_label("grid_view")
            self.toggle_button.set_tooltip_text(
                tr('text.tiling_mode_niri_scroll_mod_shift_m')
            )
            self.toggle_button.remove_css_class("active")

    def update_layout(self):
        bar = (
            user_settings.interface.bar
            if user_settings.interface.modules.bar_id.window_mode == 0
            else user_settings.interface.bar2
        )
        self.container.set_vertical(bar.vertical)
        if bar.vertical:
            self.container.set_halign("fill")
            self.container.set_valign("center")
            self.container.set_hexpand(True)
            self.container.set_vexpand(False)
        else:
            self.container.set_halign("center")
            self.container.set_valign("fill")
            self.container.set_hexpand(False)
            self.container.set_vexpand(True)

    def widget(self):
        return self.container


class MinimizedWindows:
    def __init__(self):
        self.icon = widgets.Label(
            label="inventory_2",
            css_classes=["m3-icon", "window-mode-icon"],
            halign="center",
            valign="center",
        )
        self.count_label = widgets.Label(
            label="0",
            css_classes=["window-mode-count"],
            halign="center",
            valign="center",
        )
        self.button_content = widgets.Box(
            spacing=4,
            valign="center",
            halign="center",
            child=[self.icon, self.count_label],
        )
        self.button = widgets.Button(
            child=self.button_content,
            css_classes=["minimized-windows-button"],
            tooltip_text=tr('text.minimized_windows.window_mode'),
            on_click=lambda _: self.open_popover(),
        )
        self.minimize_icon = widgets.Label(
            label="minimize",
            css_classes=["m3-icon", "window-mode-icon"],
            halign="center",
            valign="center",
        )
        self.minimize_button = widgets.Button(
            child=self.minimize_icon,
            css_classes=["minimized-windows-button"],
            tooltip_text=tr('text.minimize_focused_window_mod_m'),
            on_click=lambda _: window_modes.minimize_focused_window(),
        )
        self.container = widgets.Box(
            css_classes=["minimized-windows"],
            spacing=2,
            child=[self.button, self.minimize_button],
        )
        self._popover = None

        window_modes.add_minimized_listener(self.update_minimized)
        self._niri = NiriService.get_default()
        if self._niri.is_available:
            self._niri.connect(
                "notify::windows", self._on_niri_state_changed
            )
            self._niri.connect(
                "notify::workspaces", self._on_niri_state_changed
            )
        window_modes.refresh_minimized_from_niri()
        self.update_minimized(window_modes.get_minimized_windows())
        self.update_layout()

    def _on_niri_state_changed(self, *_):
        window_modes.refresh_minimized_from_niri()

    def open_popover(self):
        windows = window_modes.refresh_minimized_from_niri()
        if not windows:
            return

        menu_items = []
        for window in windows:
            title = window.get("title") or tr('text.untitled_window')
            menu_items.append(
                IgnisMenuItem(
                    label=title,
                    on_activate=lambda item, wid=window["id"]: window_modes.restore_window(wid),
                )
            )

        if self._popover is not None:
            self._popover.unparent()
        self._popover = widgets.PopoverMenu(model=IgnisMenuModel(*menu_items))
        self.button_content.append(self._popover)
        self._popover.popup()

    def update_minimized(self, windows):
        count = len(windows)
        self.count_label.set_label(str(count))
        if count:
            self.button.set_tooltip_text(
                tr('bar.minimized_count', count=count)
            )
        else:
            self.button.set_tooltip_text(tr('text.no_minimized_windows'))
        self.update_visibility()

    def update_visibility(self):
        self.container.set_visible(
            user_settings.interface.modules.visibility.minimized_windows
        )
        self.button.set_visible(len(window_modes.get_minimized_windows()) > 0)

    def update_layout(self):
        bar = (
            user_settings.interface.bar
            if user_settings.interface.modules.bar_id.minimized_windows == 0
            else user_settings.interface.bar2
        )
        self.container.set_vertical(bar.vertical)
        if bar.vertical:
            self.container.set_halign("fill")
            self.container.set_valign("center")
            self.container.set_hexpand(True)
            self.container.set_vexpand(False)
        else:
            self.container.set_halign("center")
            self.container.set_valign("fill")
            self.container.set_hexpand(False)
            self.container.set_vexpand(True)
        self.button_content.set_vertical(bar.vertical)

    def widget(self):
        return self.container
