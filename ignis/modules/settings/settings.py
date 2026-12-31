from i18n import tr
from ignis import widgets
from modules.m3components import Button
from .tabs import (
    QuickTab,
    AppearanceTab,
    InterfaceTab,
    BindsTab,
    NetworkTab,
    BluetoothTab,
    AboutTab,
    ServicesTab,
)
from modules.m3components import NavigationRail
from ignis.app import IgnisApp


class Settings(widgets.RegularWindow):
    def __init__(self):
        self.reload_button = Button.button(
            icon="restart_alt",
            type="tonal",
            visible=True,
            shape="square",
            on_click=lambda x: IgnisApp.get_initialized().reload(),
            css_classes=["reload-button"],
            tooltip_text=tr('text.reload_exo'),
            hexpand=True,
            halign="fill",
            margin_start=10,
            margin_end=10,
            margin_bottom=10,
        )

        self._current_tab = None
        self._view_ready = False
        self._built_tab = None

        self.content_scroll = widgets.Scroll(
            hexpand=True,
            vexpand=True,
            halign="fill",
            hscrollbar_policy="never",
            vscrollbar_policy="automatic",
        )

        self.tabs = {
            "quick": ("bolt", tr('text.quick')),
            "appearance": ("palette", tr('text.appearance')),
            "interface": ("tune", tr('text.interface')),
            "binds": ("keyboard_command_key", tr('text.keybinds')),
            "services": ("api", tr('text.services')),
            "network": ("network_wifi", tr('text.network')),
            "bluetooth": ("bluetooth", tr('text.bluetooth')),
            "about": ("info", tr('text.system')),
        }

        self.active_tab_label = widgets.Label(
            label="", css_classes=["active-tab-label"]
        )

        rail = NavigationRail(self.tabs, on_select=self.switch_tab, default="quick")
        rail.vexpand = False
        rail.valign = "start"
        rail.hexpand = False
        rail.set_spacing(2)
        for tab_button in rail.buttons.values():
            if tab_button.get_child() is not None:
                tab_button.get_child().set_spacing(2)

        rail_scroll = widgets.Scroll(
            hexpand=False,
            vexpand=True,
            hscrollbar_policy="never",
            vscrollbar_policy="automatic",
            child=rail,
        )
        sidebar = widgets.Box(
            vertical=True,
            vexpand=True,
            css_classes=["settings-sidebar"],
            child=[rail_scroll, self.reload_button],
        )

        super().__init__(
            css_classes=["settings-window"],
            default_width=1200,
            default_height=900,
            hide_on_close=True,
            visible=False,
            title=tr('text.exo_settings'),
            namespace="Settings",
            child=widgets.Box(
                vertical=True,
                vexpand=True,
                valign="fill",
                child=[
                    widgets.Box(
                        css_classes=["header-bar"],
                        spacing=5,
                        child=[
                            widgets.Label(
                                label="settings", css_classes=["header-title-icon"]
                            ),
                            widgets.Label(
                                label=tr('text.exo_settings'), css_classes=["header-title"]
                            ),
                            widgets.Label(
                                label=">", css_classes=["breadcrumb-separator"]
                            ),
                            self.active_tab_label,
                        ],
                    ),
                    widgets.Box(
                        vexpand=True,
                        child=[
                            sidebar,
                            self.content_scroll,
                        ],
                    ),
                ],
            ),
        )

        self._view_ready = True
        self.connect("notify::visible", self._on_visible)

    def _on_visible(self, *_):
        if self.visible and self._current_tab and self._built_tab is None:
            self._build_tab(self._current_tab)

    def switch_tab(self, key):
        self._current_tab = key
        self.active_tab_label.label = self.tabs[key][1]

        if not self._view_ready or not self.visible:
            return
        self._build_tab(key)

    def _build_tab(self, key):
        tabs = {
            "quick": QuickTab,
            "appearance": AppearanceTab,
            "interface": InterfaceTab,
            "binds": BindsTab,
            "services": ServicesTab,
            "network": NetworkTab,
            "bluetooth": BluetoothTab,
            "about": AboutTab,
        }
        tab_class = tabs.get(key)
        if tab_class is None:
            return
        self._built_tab = key
        self.content_scroll.set_child(tab_class())
