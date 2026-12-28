from warnings import showwarning
from ignis import widgets, utils
from modules.m3components import Button
from scripts import BarStyles, send_notification, keyboard_layouts, LAYOUTS, SWITCH_OPTIONS
from user_settings import user_settings
from ..widgets import (
    CategoryLabel,
    make_toggle_buttons,
    make_independent_toggle_buttons,
    SwitchRow,
    SettingsRow,
)
from ignis.app import IgnisApp

app = IgnisApp.get_initialized()


class KeyboardCategory(widgets.Box):
    def __init__(self):
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[CategoryLabel("Keyboard", "keyboard")],
        )

        self.selected_box = widgets.Box(spacing=5, halign="start")
        self.add_button = Button.button(
            icon="add",
            label="Add Layout",
            on_click=lambda _: self._toggle_picker(),
            shape="round",
            size="s",
        )
        self.add_wrapper = widgets.Box(child=[self.add_button])
        top_row = widgets.Box(spacing=5, halign="start")
        top_row.append(self.selected_box)
        top_row.append(self.add_wrapper)
        self.available_grid = widgets.Grid(
            column_spacing=5,
            row_spacing=5,
            column_homogeneous=True,
            hexpand=True,
            halign="fill",
            visible=False,
        )
        self.available_separator = widgets.Separator(visible=False)
        self.layouts_container = widgets.Box(
            vertical=True, spacing=8, halign="fill", hexpand=True
        )
        self.layouts_container.append(top_row)
        self.layouts_container.append(self.available_separator)
        self.layouts_container.append(self.available_grid)
        self._available_buttons = []
        self._last_codes = None
        self._last_options = None

        self.append(
            SettingsRow(
                title="Keyboard Layouts",
                description="Layouts enabled for switching. Click a layout to remove it, or use Add Layout to add another one.",
                vertical=True,
                child=[self.layouts_container],
            )
        )

        self.append(widgets.Separator())

        self.option_buttons = {}
        options_grid = widgets.Grid(
            column_spacing=5,
            row_spacing=5,
            column_homogeneous=True,
            hexpand=True,
            halign="fill",
        )
        for i, (label, option) in enumerate(SWITCH_OPTIONS):
            btn = Button.button(
                label=label,
                on_click=lambda _, o=option: self._toggle_option(o),
                shape="square",
                hexpand=True,
                halign="fill",
                size="xs",
            )
            self.option_buttons[option] = btn
            options_grid.attach(btn, i % 4, i // 4, 1, 1)

        self.append(
            SettingsRow(
                title="Switch Shortcut",
                description="Choose how to switch keyboard language. You can enable several at once.",
                vertical=True,
                child=[options_grid],
            )
        )

        self._update_state()
        self._poll = utils.Poll(500, lambda _: self._update_state())
        self.connect("destroy", lambda *_: self._poll.cancel())

    def _set_selected(self, btn, selected):
        if selected:
            btn.remove_css_class("tonal")
            btn.add_css_class("filled")
            btn.add_css_class("active")
        else:
            btn.remove_css_class("filled")
            btn.remove_css_class("active")
            btn.add_css_class("tonal")

    def _rebuild_layouts(self, codes):
        for child in list(self.selected_box.child):
            self.selected_box.remove(child)
        labels = {code: native for code, display, label, native in LAYOUTS}
        for code in codes:
            chip = widgets.Button(
                css_classes=["m3-button", "filled", "xs", "round", "layout-chip"],
                on_click=lambda _, c=code: self._remove_layout(c),
                tooltip_text="Remove layout",
                child=widgets.Box(
                    spacing=4,
                    child=[
                        widgets.Label(
                            label=labels.get(code, code.upper()),
                            css_classes=["m3-button-label"],
                        ),
                        widgets.Label(
                            label="close",
                            css_classes=["m3-icon", "layout-chip-close"],
                        ),
                    ],
                ),
            )
            self.selected_box.append(chip)

    def _rebuild_available(self, codes):
        for child in self._available_buttons:
            self.available_grid.remove(child)
        self._available_buttons = []
        available = [
            (code, native)
            for code, display, label, native in LAYOUTS
            if code not in codes
        ]
        for i, (code, native) in enumerate(available):
            btn = Button.button(
                label=native,
                on_click=lambda _, c=code: self._add_layout(c),
                shape="square",
                hexpand=True,
                halign="fill",
                size="xs",
            )
            self._available_buttons.append(btn)
            self.available_grid.attach(btn, i % 4, i // 4, 1, 1)
        if not available:
            self.available_grid.set_visible(False)
            self.available_separator.set_visible(False)

    def _toggle_picker(self):
        if self.available_grid.get_visible():
            self.available_grid.set_visible(False)
            self.available_separator.set_visible(False)
            return
        self._rebuild_available(keyboard_layouts.configured_codes())
        if self._available_buttons:
            self.available_separator.set_visible(True)
            self.available_grid.set_visible(True)

    def _add_layout(self, code):
        codes = keyboard_layouts.configured_codes()
        if code not in codes:
            codes.append(code)
            keyboard_layouts.set_configured_codes(codes)
        self._update_state()

    def _remove_layout(self, code):
        codes = keyboard_layouts.configured_codes()
        if code in codes and len(codes) > 1:
            codes = [c for c in codes if c != code]
            keyboard_layouts.set_configured_codes(codes)
        self._update_state()

    def _toggle_option(self, option):
        options = [
            o
            for o in keyboard_layouts.configured_options()
            if o.startswith("grp:")
        ]
        if option in options:
            options.remove(option)
        else:
            options.append(option)
        keyboard_layouts.set_configured_options(options)
        self._update_state()

    def _update_state(self):
        codes = keyboard_layouts.configured_codes()
        if codes != self._last_codes:
            self._last_codes = list(codes)
            self._rebuild_layouts(codes)
            if self.available_grid.get_visible():
                self._rebuild_available(codes)

        options = keyboard_layouts.configured_options()
        if options != self._last_options:
            self._last_options = list(options)
            for option, btn in self.option_buttons.items():
                self._set_selected(btn, option in options)


class BarCategory(widgets.Box):
    def __init__(self):
        bar = user_settings.interface.bar
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
        )

        self.append(CategoryLabel("Bar", "toolbar"))

        self.append(
            SettingsRow(
                title="Position",
                description="Pick a side for the bar to be located.",
                child=[
                    make_toggle_buttons(
                        [
                            ("Top", "top", "align_vertical_top"),
                            ("Bottom", "bottom", "align_vertical_bottom"),
                            ("Left", "left", "align_horizontal_left"),
                            ("Right", "right", "align_horizontal_right"),
                        ],
                        lambda: bar.side,
                        BarStyles.setSide,
                        on_any_click=None,
                    )
                ],
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Density",
                description="Pick between 4 different density options.",
                child=[
                    make_toggle_buttons(
                        [
                            ("Cozy", 0, "density_large"),
                            ("Comfortable", 1, "density_medium"),
                            ("Compact", 2, "density_small"),
                            ("Condensed", 3, "list"),
                        ],
                        lambda: bar.density,
                        BarStyles.setCompact,
                        on_any_click=None,
                    )
                ],
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Extra Modifiers",
                description="Add extra modifiers to the bar (You can select multiple).",
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                "Floating",
                                bar.get_floating,
                                BarStyles.setFloating,
                                "page_header",
                            ),
                            (
                                "Separated",
                                bar.get_separation,
                                BarStyles.setSeparation,
                                "more_horiz",
                            ),
                            (
                                "Centered",
                                bar.get_centered,
                                BarStyles.setBarCenter,
                                "code",
                            ),
                        ]
                    )
                ],
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Backgrounds",
                description="Add or remove the backgrounds of the Bar/Modules.",
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                "Bar",
                                bar.get_bar_background,
                                BarStyles.setBarBackground,
                                "toolbar",
                            ),
                            (
                                "Modules",
                                bar.get_module_backgrounds,
                                BarStyles.setModuleBackgrounds,
                                "more_horiz",
                            ),
                        ]
                    )
                ],
            )
        )


class Bar2Category(widgets.Box):
    def __init__(self):
        bar = user_settings.interface.bar2
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
        )

        self.append(CategoryLabel("Second Bar", "bottom_navigation"))

        self.append(
            SettingsRow(
                description="The second bar will be automatically enabled if any modules are located in it.\nIt will automatically be disabled if there are no modules located in it.\nNote: If any disabled modules are located in the second bar, it will still be enabled.",
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Position",
                description="Pick a side for the bar to be located.",
                child=[
                    make_toggle_buttons(
                        [
                            ("Top", "top", "align_vertical_top"),
                            ("Bottom", "bottom", "align_vertical_bottom"),
                            ("Left", "left", "align_horizontal_left"),
                            ("Right", "right", "align_horizontal_right"),
                        ],
                        lambda: bar.side,
                        BarStyles.setSide,
                        on_any_click=None,
                        bar_id=1,
                    )
                ],
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Density",
                description="Pick between 4 different density options.",
                child=[
                    make_toggle_buttons(
                        [
                            ("Cozy", 0, "density_large"),
                            ("Comfortable", 1, "density_medium"),
                            ("Compact", 2, "density_small"),
                            ("Condensed", 3, "list"),
                        ],
                        lambda: bar.density,
                        BarStyles.setCompact,
                        on_any_click=None,
                        bar_id=1,
                    )
                ],
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Extra Modifiers",
                description="Add extra modifiers to the bar (You can select multiple).",
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                "Floating",
                                bar.get_floating,
                                BarStyles.setFloating,
                                "page_header",
                            ),
                            (
                                "Separated",
                                bar.get_separation,
                                BarStyles.setSeparation,
                                "more_horiz",
                            ),
                            (
                                "Centered",
                                bar.get_centered,
                                BarStyles.setBarCenter,
                                "code",
                            ),
                        ],
                        bar_id=1,
                    )
                ],
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title="Backgrounds",
                description="Add or remove the backgrounds of the Bar/Modules.",
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                "Bar",
                                bar.get_bar_background,
                                BarStyles.setBarBackground,
                                "toolbar",
                            ),
                            (
                                "Modules",
                                bar.get_module_backgrounds,
                                BarStyles.setModuleBackgrounds,
                                "more_horiz",
                            ),
                        ],
                        bar_id=1,
                    )
                ],
            )
        )


class BarModuleSettings(SettingsRow):
    def __init__(self, name: str, widget_name: str, description: str):
        self._widget_name = widget_name

        super().__init__(
            title=f"{name} Widget",
            description=description,
            css_classes=["module-options"],
            child=[
                widgets.Box(
                    vertical=False,
                    child=[
                        make_toggle_buttons(
                            [
                                (None, 0, "timer_1"),
                                (None, 1, "timer_2"),
                            ],
                            lambda: getattr(
                                user_settings.interface.modules.bar_id,
                                self._widget_name,
                            ),
                            self._set_widget_bar_id,
                            on_any_click=None,
                            widget=self._widget_name,
                        ),
                    ],
                ),
                widgets.Separator(),
                widgets.Box(
                    vertical=False,
                    child=[
                        make_toggle_buttons(
                            [
                                ("Start", 0),
                                ("Center", 1),
                                ("End", 2),
                            ],
                            lambda: getattr(
                                user_settings.interface.modules.location,
                                self._widget_name,
                            ),
                            self._set_widget_location,
                            on_any_click=None,
                            widget=self._widget_name,
                        ),
                    ],
                ),
                widgets.Separator(),
                widgets.Switch(
                    vexpand=False,
                    valign="center",
                    active=getattr(
                        user_settings.interface.modules.visibility,
                        self._widget_name,
                    ),
                    on_change=self._set_widget_visibility,
                ),
            ],
        )

    def _set_widget_location(self, _, value):
        BarStyles.setWidgetLocation(self._widget_name, value)

    def _set_widget_visibility(self, _, active: bool):
        BarStyles.setWidgetVisibility(self._widget_name, active)

    def _set_widget_bar_id(self, _, value):
        BarStyles.setWidgetBarID(self._widget_name, value)


class BarModulesCategory(widgets.Box):
    def __init__(self):
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[
                CategoryLabel("Bar Modules", "dashboard_2"),
            ],
        )

        modules = {
            "launcher": {
                "name": "Launcher",
                "widget": "launcher",
                "description": "Button to open the Launcher.",
            },
            "window_info": {
                "name": "Window Info",
                "widget": "window_info",
                "description": "Shows information about the active window.",
            },
            "media": {
                "name": "Media",
                "widget": "media",
                "description": "Shows the currently playing media with controls.",
            },
            "workspaces": {
                "name": "Workspaces",
                "widget": "workspaces",
                "description": "Shows a list of workspaces.",
            },
            "tasks": {
                "name": "Tasks",
                "widget": "tasks",
                "description": "Shows pinned and currently running applications.",
            },
            "recording_indicator": {
                "name": "Recording Indicator",
                "widget": "recording_indicator",
                "description": "Shows the current recording status.",
            },
            "systeminfotray": {
                "name": "System Tray",
                "widget": "systeminfotray",
                "description": "Shows system tray icons.",
            },
            "clock": {
                "name": "Clock",
                "widget": "clock",
                "description": "Shows the current time and date.",
            },
            "window_mode": {
                "name": "Window Mode",
                "widget": "window_mode",
                "description": "Toggle tiling/desktop mode and minimize the focused window.",
            },
            "minimized_windows": {
                "name": "Minimized Windows",
                "widget": "minimized_windows",
                "description": "Shows minimized windows and restores them on click.",
            },
            "keyboard_layout": {
                "name": "Language Indicator",
                "widget": "keyboard_layout",
                "description": "Shows the current keyboard language. Click to switch.",
            },
        }

        for module in modules.values():
            name = module["name"]
            widget_name = module["widget"]
            description = module["description"]

            self.append(BarModuleSettings(name, widget_name, description))
            if module != list(modules.values())[-1]:
                self.append(widgets.Separator())


class ExtraBarCategory(widgets.Box):
    options = user_settings.interface.modules.options

    def __init__(self):
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[
                CategoryLabel("Extra Module Options", "settings"),
                SettingsRow(
                    title="Workspace Indicator Style",
                    description="Pick between 3 different Workspace Indicator styles.",
                    child=[
                        make_toggle_buttons(
                            [
                                ("Icons", "windows", "photo"),
                                ("Numbers", "numbers", "counter_1"),
                                ("Dots", "dots", "more_horiz"),
                            ],
                            lambda: self.options.workspaces_style,
                            BarStyles.setWorkspacesStyle,
                            on_any_click=None,
                        )
                    ],
                ),
                widgets.Separator(),
                SwitchRow(
                    title="Fixed Workspaces",
                    description="Show a specific amount of workspaces",
                    active=self.options.fixed_workspaces_enabled,
                    on_change=lambda x,
                    active: self.options.set_fixed_workspaces_enabled(active),
                ),
                widgets.Separator(),
                SettingsRow(
                    title="Fixed Workspaces Amount",
                    description="How many workspaces to show.",
                    child=[
                        widgets.SpinButton(
                            min=1,
                            max=20,
                            step=1,
                            value=self.options.fixed_workspaces_amount,
                            on_change=lambda x,
                            value: self.options.set_fixed_workspaces_amount(int(value)),
                        )
                    ],
                ),
                widgets.Separator(),
                SwitchRow(
                    title="Use 24 hour time",
                    description="Toggle between 12-hour (AM/PM) and 24-hour time formats.",
                    active=self.options.military_time,
                    on_change=lambda x, active: BarStyles.setMilitaryTime(active),
                ),
                widgets.Separator(),
                SwitchRow(
                    title="Show the date",
                    description="Toggle the visibility of the date in the bar.",
                    active=self.options.show_date,
                    on_change=lambda x, active: BarStyles.setDateVisibility(active),
                ),
                widgets.Separator(),
                SwitchRow(
                    title="Swap the day and month",
                    description="Use the American date format.",
                    active=self.options.day_month_swapped,
                    on_change=lambda x, active: BarStyles.setDayMonthSwapped(active),
                ),
            ],
        )


class MiscCategory(widgets.Box):
    screen_corners = user_settings.interface.misc.screen_corners

    def __init__(self):
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[
                CategoryLabel("Miscellaneous", "more_horiz"),
                SwitchRow(
                    title="Rounded Shell Corners",
                    description="Add a curve outside the shell that warps around the screen.",
                    active=user_settings.interface.misc.shell_corners,
                    on_change=lambda x, active: BarStyles.setShellCorners(active),
                ),
                widgets.Separator(),
                SettingsRow(
                    title="Rounded Screen Corners",
                    description="Round the corners of the screen.",
                    child=[
                        make_toggle_buttons(
                            [
                                ("Disabled", "disabled", "close"),
                                (
                                    "When not fullscreen",
                                    "not_fullscreen",
                                    "fullscreen_exit",
                                ),
                                ("Always", "always", "check"),
                            ],
                            lambda: user_settings.interface.misc.screen_corners,
                            BarStyles.setScreenCorners,
                            on_any_click=None,
                        ),
                    ],
                ),
            ],
        )


class InterfaceTab(widgets.Box):
    def __init__(self):
        super().__init__(
            vertical=True,
            spacing=8,
            css_classes=["settings-body"],
            hexpand=False,
            halign="center",
            width_request=800,
        )
        self.append(KeyboardCategory())
        self.append(BarCategory())
        self.append(Bar2Category())
        self.append(BarModulesCategory())
        self.append(ExtraBarCategory())
        self.append(MiscCategory())
        self.hexpand = True
        self.vexpand = True
