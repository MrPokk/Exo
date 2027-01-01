import os
from i18n import languages, tr
from warnings import showwarning
from gi.repository import Gtk
from ignis import widgets, utils
from ignis.app import IgnisApp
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


class KeyboardCategory(widgets.Box):
    def __init__(self):
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[CategoryLabel(tr('text.keyboard'), "keyboard")],
        )

        self.selected_box = widgets.Box(spacing=5, halign="start")
        self.add_button = Button.button(
            icon="add",
            label=tr('text.add_layout'),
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
                title=tr('text.keyboard_layouts'),
                description=tr('text.layouts_enabled_for_switching_click_a_layout_to_remove_it_or_use_add_layout_to_add_another_one'),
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
                title=tr('text.switch_shortcut'),
                description=tr('text.choose_how_to_switch_keyboard_language_you_can_enable_several_at_once'),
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
                tooltip_text=tr('text.remove_layout'),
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

        self.append(CategoryLabel(tr('text.bar'), "toolbar"))

        self.append(
            SettingsRow(
                title=tr('text.position'),
                description=tr('text.pick_a_side_for_the_bar_to_be_located'),
                child=[
                    make_toggle_buttons(
                        [
                            (tr('text.top'), "top", "align_vertical_top"),
                            (tr('text.bottom'), "bottom", "align_vertical_bottom"),
                            (tr('text.left'), "left", "align_horizontal_left"),
                            (tr('text.right'), "right", "align_horizontal_right"),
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
                title=tr('text.density'),
                description=tr('text.pick_between_4_different_density_options'),
                child=[
                    make_toggle_buttons(
                        [
                            (tr('text.cozy'), 0, "density_large"),
                            (tr('text.comfortable'), 1, "density_medium"),
                            (tr('text.compact'), 2, "density_small"),
                            (tr('text.condensed'), 3, "list"),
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
                title=tr('text.extra_modifiers'),
                description=tr('text.add_extra_modifiers_to_the_bar_you_can_select_multiple'),
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                tr('text.floating'),
                                bar.get_floating,
                                BarStyles.setFloating,
                                "page_header",
                            ),
                            (
                                tr('text.separated'),
                                bar.get_separation,
                                BarStyles.setSeparation,
                                "more_horiz",
                            ),
                            (
                                tr('text.centered'),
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
                title=tr('text.backgrounds'),
                description=tr('text.add_or_remove_the_backgrounds_of_the_bar_modules'),
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                tr('text.bar'),
                                bar.get_bar_background,
                                BarStyles.setBarBackground,
                                "toolbar",
                            ),
                            (
                                tr('text.modules'),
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

        self.append(CategoryLabel(tr('text.second_bar'), "bottom_navigation"))

        self.append(
            SettingsRow(
                description=tr('text.the_second_bar_will_be_automatically_enabled_if_any_modules_are_located_in_it_it_will_automatically_be_disabled_if_there_are_no_modules_located_in_it_note_if_any_disabled_modules_are_located_in_the_second_bar_it_will_still_be_enabled'),
            )
        )

        self.append(widgets.Separator())

        self.append(
            SettingsRow(
                title=tr('text.position'),
                description=tr('text.pick_a_side_for_the_bar_to_be_located'),
                child=[
                    make_toggle_buttons(
                        [
                            (tr('text.top'), "top", "align_vertical_top"),
                            (tr('text.bottom'), "bottom", "align_vertical_bottom"),
                            (tr('text.left'), "left", "align_horizontal_left"),
                            (tr('text.right'), "right", "align_horizontal_right"),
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
                title=tr('text.density'),
                description=tr('text.pick_between_4_different_density_options'),
                child=[
                    make_toggle_buttons(
                        [
                            (tr('text.cozy'), 0, "density_large"),
                            (tr('text.comfortable'), 1, "density_medium"),
                            (tr('text.compact'), 2, "density_small"),
                            (tr('text.condensed'), 3, "list"),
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
                title=tr('text.extra_modifiers'),
                description=tr('text.add_extra_modifiers_to_the_bar_you_can_select_multiple'),
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                tr('text.floating'),
                                bar.get_floating,
                                BarStyles.setFloating,
                                "page_header",
                            ),
                            (
                                tr('text.separated'),
                                bar.get_separation,
                                BarStyles.setSeparation,
                                "more_horiz",
                            ),
                            (
                                tr('text.centered'),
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
                title=tr('text.backgrounds'),
                description=tr('text.add_or_remove_the_backgrounds_of_the_bar_modules'),
                child=[
                    make_independent_toggle_buttons(
                        [
                            (
                                tr('text.bar'),
                                bar.get_bar_background,
                                BarStyles.setBarBackground,
                                "toolbar",
                            ),
                            (
                                tr('text.modules'),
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
            title=tr("bar.widget", name=name),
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
                                (tr('text.start'), 0),
                                (tr('text.center'), 1),
                                (tr('text.end'), 2),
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
                CategoryLabel(tr('text.bar_modules'), "dashboard_2"),
            ],
        )

        modules = {
            "launcher": {
                "name": tr('text.launcher'),
                "widget": "launcher",
                "description": tr('text.button_to_open_the_launcher'),
            },
            "window_info": {
                "name": tr('text.window_info'),
                "widget": "window_info",
                "description": tr('text.shows_information_about_the_active_window'),
            },
            "media": {
                "name": tr('text.media'),
                "widget": "media",
                "description": tr('text.shows_the_currently_playing_media_with_controls'),
            },
            "workspaces": {
                "name": tr('text.workspaces'),
                "widget": "workspaces",
                "description": tr('text.shows_a_list_of_workspaces'),
            },
            "tasks": {
                "name": tr('text.tasks'),
                "widget": "tasks",
                "description": tr('text.shows_pinned_and_currently_running_applications'),
            },
            "recording_indicator": {
                "name": tr('text.recording_indicator'),
                "widget": "recording_indicator",
                "description": tr('text.shows_the_current_recording_status'),
            },
            "systeminfotray": {
                "name": tr('text.system_tray'),
                "widget": "systeminfotray",
                "description": tr('text.shows_system_tray_icons'),
            },
            "clock": {
                "name": tr('text.clock'),
                "widget": "clock",
                "description": tr('text.shows_the_current_time_and_date'),
            },
            "window_mode": {
                "name": tr('text.window_mode'),
                "widget": "window_mode",
                "description": tr('text.toggle_tiling_desktop_mode_and_minimize_the_focused_window'),
            },
            "minimized_windows": {
                "name": tr('text.minimized_windows'),
                "widget": "minimized_windows",
                "description": tr('text.shows_minimized_windows_and_restores_them_on_click'),
            },
            "keyboard_layout": {
                "name": tr('text.language_indicator'),
                "widget": "keyboard_layout",
                "description": tr('text.shows_the_current_keyboard_language_click_to_switch'),
            },
            "power": {
                "name": tr('text.power'),
                "widget": "power",
                "description": tr('text.button_to_open_the_power_menu'),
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
                CategoryLabel(tr('text.extra_module_options'), "settings"),
                SettingsRow(
                    title=tr('text.workspace_indicator_style'),
                    description=tr('text.pick_between_3_different_workspace_indicator_styles'),
                    child=[
                        make_toggle_buttons(
                            [
                                (tr('text.icons'), "windows", "photo"),
                                (tr('text.numbers'), "numbers", "counter_1"),
                                (tr('text.dots'), "dots", "more_horiz"),
                            ],
                            lambda: self.options.workspaces_style,
                            BarStyles.setWorkspacesStyle,
                            on_any_click=None,
                        )
                    ],
                ),
                widgets.Separator(),
                SwitchRow(
                    title=tr('text.fixed_workspaces'),
                    description=tr('text.show_a_specific_amount_of_workspaces'),
                    active=self.options.fixed_workspaces_enabled,
                    on_change=lambda x,
                    active: self.options.set_fixed_workspaces_enabled(active),
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.fixed_workspaces_amount'),
                    description=tr('text.how_many_workspaces_to_show'),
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
                    title=tr('text.use_24_hour_time'),
                    description=tr('text.toggle_between_12_hour_am_pm_and_24_hour_time_formats'),
                    active=self.options.military_time,
                    on_change=lambda x, active: BarStyles.setMilitaryTime(active),
                ),
                widgets.Separator(),
                SwitchRow(
                    title=tr('text.show_the_date'),
                    description=tr('text.toggle_the_visibility_of_the_date_in_the_bar'),
                    active=self.options.show_date,
                    on_change=lambda x, active: BarStyles.setDateVisibility(active),
                ),
                widgets.Separator(),
                SwitchRow(
                    title=tr('text.swap_the_day_and_month'),
                    description=tr('text.use_the_american_date_format'),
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
                CategoryLabel(tr('text.miscellaneous'), "more_horiz"),
                SwitchRow(
                    title=tr('text.rounded_shell_corners'),
                    description=tr('text.add_a_curve_outside_the_shell_that_warps_around_the_screen'),
                    active=user_settings.interface.misc.shell_corners,
                    on_change=lambda x, active: BarStyles.setShellCorners(active),
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.rounded_screen_corners'),
                    description=tr('text.round_the_corners_of_the_screen'),
                    child=[
                        make_toggle_buttons(
                            [
                                (tr('text.disabled'), "disabled", "close"),
                                (
                                    tr('text.when_not_fullscreen'),
                                    "not_fullscreen",
                                    "fullscreen_exit",
                                ),
                                (tr('text.always'), "always", "check"),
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
        choices = {
            "system": tr("language.system").strip(),
            **{code: name.strip() for code, name in languages().items()},
        }
        codes = list(choices)
        selected = user_settings.interface.language
        current = selected if selected in codes else "system"
        options = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        popover = Gtk.Popover(has_arrow=False, child=options)
        popover.set_offset(0, 8)
        for code, name in choices.items():
            option = Gtk.Button(child=Gtk.Label(label=name, xalign=0))
            option.add_css_class("language-option")
            if code == current:
                option.add_css_class("selected")
            option.connect(
                "clicked",
                lambda _, code=code: (popover.popdown(), self._set_language(code)),
            )
            options.append(option)

        header = Gtk.Box(spacing=8)
        header.append(Gtk.Label(label=choices[current], xalign=0, hexpand=True))
        header.append(Gtk.Image(icon_name="pan-down-symbolic"))
        chooser = Gtk.MenuButton(popover=popover, child=header)
        chooser.add_css_class("language-dropdown")
        chooser.set_size_request(180, -1)
        chooser.set_halign(Gtk.Align.END)
        self.append(
            widgets.Box(
                vertical=False,
                spacing=12,
                valign="center",
                css_classes=["settings-row", "language-row"],
                child=[
                    widgets.Label(
                        label=tr("language.title"),
                        css_classes=["settings-row-title"],
                        wrap=True,
                        wrap_mode="word_char",
                        halign="start",
                        hexpand=True,
                    ),
                    chooser,
                ],
                halign="fill",
            )
        )
        self.append(KeyboardCategory())
        self.append(BarCategory())
        self.append(Bar2Category())
        self.append(BarModulesCategory())
        self.append(ExtraBarCategory())
        self.append(MiscCategory())
        self.hexpand = True
        self.vexpand = True

    @staticmethod
    def _set_language(code):
        if user_settings.interface.language == code:
            return
        user_settings.interface.language = code
        user_settings.save_to_file(
            os.path.expanduser("~/.config/ignis/user_settings.json")
        )
        IgnisApp.get_initialized().reload()
