from i18n import tr
from gi.repository import Gtk
from ignis.menu_model import IgnisMenuItem, IgnisMenuModel, IgnisMenuSeparator
from ignis.services.applications import ApplicationsService
from ignis.services.applications.application import Application
from ignis.window_manager import WindowManager
from user_settings import user_settings

from ignis import utils, widgets
from modules.m3components import NewButton
from pinned import get_pinned_apps, is_pinned, pin_app, unpin_app
from scripts import window_modes

applications = ApplicationsService.get_default()
window_manager = WindowManager.get_default()

GRID_COLUMNS = 5


class AppItem(widgets.Button):
    def __init__(
        self,
        application: Application,
        launcher_instance: "Launcher",
        is_featured: bool = False,
        layout: str = "grid",
    ) -> None:
        self._application = application
        self._launcher = launcher_instance

        if is_featured or layout == "list":
            child_widget = widgets.Box(
                vertical=False,
                spacing=10,
                halign="start",
                valign="center",
                child=[
                    widgets.Icon(
                        image=application.icon, pixel_size=32, halign="center"
                    ),
                    widgets.Box(
                        vertical=True,
                        halign="start",
                        valign="center",
                        child=[
                            widgets.Label(
                                label=application.name,
                                halign="start",
                                css_classes=["app-label"],
                                ellipsize="end",
                            ),
                            widgets.Label(
                                label=application.description,
                                halign="start",
                                css_classes=["app-description"],
                                ellipsize="end",
                            )
                            if application.description
                            else None,
                        ],
                    ),
                ],
            )
        else:  # grid layout
            child_widget = widgets.Box(
                vertical=True,
                spacing=5,
                halign="center",
                valign="center",
                child=[
                    widgets.Icon(
                        image=application.icon, pixel_size=32, halign="center"
                    ),
                    widgets.Label(
                        label=application.name,
                        halign="center",
                        css_classes=["app-label"],
                        ellipsize="end",
                    ),
                ],
            )

        super().__init__(
            on_click=lambda x: self.launch(),
            css_classes=["app-item"],
            halign="fill",
            hexpand=True,
            child=child_widget,
        )

        if is_featured or layout == "list":
            self.set_size_request(100, 50)
        else:
            self.set_size_request(100, 100)

        self._gesture = Gtk.GestureClick.new()
        self._gesture.set_button(3)
        self._gesture.connect("released", self.__on_right_click_released)
        self.add_controller(self._gesture)

    def __on_right_click_released(self, gesture, n_press, x, y):
        menu_items = [
            IgnisMenuItem(label=self._application.name, enabled=False),
            IgnisMenuSeparator(),
            IgnisMenuItem(
                label=tr('text.unpin_app') if is_pinned("launcher", self._application.id) else tr('text.pin_app'),
                on_activate=lambda item, app=self._application: (
                    self.__unpin_app() if is_pinned("launcher", app.id) else self.__pin_app()
                ),
            ),
        ]

        if self._application.actions:
            menu_items.append(IgnisMenuSeparator())
            for action in self._application.actions:
                menu_items.append(
                    IgnisMenuItem(
                        label=action.name,
                        on_activate=lambda item, act=action: (
                            act.launch(),
                            window_manager.close_window("Launcher"),
                        ),
                    )
                )

        popover = widgets.PopoverMenu(model=IgnisMenuModel(*menu_items))
        if self.get_child():
            self.get_child().append(popover)
        popover.popup()

    def __pin_app(self):
        pin_app("launcher", self._application)

    def __unpin_app(self):
        unpin_app("launcher", self._application)

    def launch(self) -> None:
        if not window_modes.restore_app_window(self._application.id):
            self._application.launch(terminal_format="kitty %command%")
        self._launcher.close_launcher()


class PinnedAppItem(widgets.Button):
    def __init__(self, application: Application, launcher_instance: "Launcher") -> None:
        self._application = application
        self._launcher = launcher_instance
        super().__init__(
            on_click=lambda x: self.launch(),
            css_classes=["pinned-item"],
            child=widgets.Box(
                halign="center",
                valign="center",
                child=[
                    widgets.Icon(image=application.icon, pixel_size=32, halign="center")
                ],
            ),
        )
        self.set_size_request(64, 64)

        self._gesture = Gtk.GestureClick.new()
        self._gesture.set_button(3)
        self._gesture.connect("released", self.__on_right_click_released)
        self.add_controller(self._gesture)

    def __on_right_click_released(self, gesture, n_press, x, y):
        menu_items = [
            IgnisMenuItem(label=self._application.name, enabled=False),
            IgnisMenuSeparator(),
            IgnisMenuItem(
                label=tr('text.unpin_app') if is_pinned("launcher", self._application.id) else tr('text.pin_app'),
                on_activate=lambda item, app=self._application: (
                    self.__unpin_app() if is_pinned("launcher", app.id) else self.__pin_app()
                ),
            ),
        ]

        if self._application.actions:
            menu_items.append(IgnisMenuSeparator())
            for action in self._application.actions:
                menu_items.append(
                    IgnisMenuItem(
                        label=action.name,
                        on_activate=lambda item, act=action: (
                            act.launch(),
                            window_manager.close_window("Launcher"),
                        ),
                    )
                )

        popover = widgets.PopoverMenu(model=IgnisMenuModel(*menu_items))
        if self.get_child():
            self.get_child().append(popover)
        popover.popup()

    def __pin_app(self):
        pin_app("launcher", self._application)

    def __unpin_app(self):
        unpin_app("launcher", self._application)

    def launch(self) -> None:
        if not window_modes.restore_app_window(self._application.id):
            self._application.launch(terminal_format="kitty %command%")
        self._launcher.close_launcher()


class Launcher(widgets.Window):
    def __init__(self):
        self._main_content_container = widgets.Box(
            vertical=True,
            spacing=0,
            css_classes=["main-content-container"],
            halign="fill",
            hexpand=True,
        )

        self._pinned_item_cache: dict[str, PinnedAppItem] = {}
        self._pinned_ids: tuple[str, ...] | None = None
        self._pinned_apps_container = widgets.Grid(
            css_classes=["pinned-apps-container"],
            height_request=64,
            vexpand=True,
        )
        self._pinned_apps_container.set_column_spacing(10)
        self._pinned_apps_container.set_row_spacing(10)

        self._pin_icon = widgets.Label(
            label="push_pin",
            css_classes=["icon", "pin-icon"],
            valign="end",
            vexpand=True,
        )
        self._pin_hint_label = widgets.Label(
            label=tr('text.right_click_on_an_item_to_pin_it'),
            css_classes=["pin-hint-label"],
            valign="start",
            vexpand=True,
        )

        self._browse_container = widgets.Box(
            vertical=True,
            spacing=0,
            halign="fill",
            hexpand=True,
        )
        self._browse_layout: str | None = None
        self._browse_built = False
        self._browse_items: dict[str, AppItem] = {}
        self._browse_sorted_ids: list[str] = []
        self._browse_layout_widget: widgets.Grid | widgets.Box | None = None
        self._browse_last_pinned_ids: frozenset[str] | None = None

        self._search_container = widgets.Box(
            vertical=True,
            spacing=5,
            halign="fill",
            hexpand=True,
        )

        self._app_container = widgets.Box(
            vertical=True,
            spacing=5,
            css_classes=["inner-box"],
            halign="fill",
            hexpand=True,
            child=[self._browse_container, self._search_container],
        )

        search_icon = widgets.Label(label="search", css_classes=["icon", "search-icon"])

        self._entry = widgets.Entry(
            placeholder_text=tr('text.search'),
            css_classes=["launcher-search"],
            on_change=self.__search,
            on_accept=self.__on_accept,
            hexpand=True,
        )

        self._clear_button = NewButton(
            on_click=self.__clear_search,
            icon="close",
            visible=False,
            size="xs",
            type="text",
            vexpand=False,
            css_classes=["clear-button"],
        )

        self._layout_button = NewButton(
            on_click=self.__toggle_layout,
            icon="",
            visible=False,
            size="xs",
            type="text",
            vexpand=False,
            css_classes=["layout-toggle-button"],
        )

        self._search_bar_container = widgets.Box(
            child=[search_icon, self._entry, self._clear_button, self._layout_button],
            spacing=5,
            css_classes=["search-bar-container"],
            hexpand=True,
        )

        self.__update_layout_button_icon()
        user_settings.interface.launcher.connect_option(
            "pinned_apps", self.refresh_pinned_apps_list
        )
        self.__populate_pinned_apps_list()

        self._main_content_container.append(self._search_bar_container)

        self._pinned_revealer = widgets.Revealer(
            transition_type="slide_down", reveal_child=True
        )
        self._pinned_revealer.set_child(self._pinned_apps_container)
        self._main_content_container.append(self._pinned_revealer)

        self._scroll_container = widgets.Scroll(
            vexpand=True,
            valign="fill",
            css_classes=["outer-box"],
            child=self._app_container,
            height_request=550,
        )
        self._scroll_container.set_overflow(Gtk.Overflow.HIDDEN)

        self._scroll_revealer = widgets.Revealer(
            transition_type="slide_down", reveal_child=False
        )
        self._scroll_revealer.set_child(self._scroll_container)
        self._main_content_container.append(self._scroll_revealer)

        self.actual_launcher_content_box = widgets.Box(
            vertical=True,
            spacing=0,
            hexpand=False,
            halign="center",
            valign="center",
            css_classes=["launcher-window"],
            child=[self._main_content_container],
        )
        self.actual_launcher_content_box.width_request = 600

        close_button = widgets.Button(
            vexpand=True,
            hexpand=True,
            can_focus=False,
            on_click=lambda x: self.close_launcher(),
        )

        main_overlay = widgets.Overlay(
            css_classes=["popup-close"],
            child=close_button,
            overlays=[self.actual_launcher_content_box],
        )

        super().__init__(
            css_classes=["popup-close"],
            hide_on_close=True,
            visible=False,
            namespace="Launcher",
            popup=False,
            layer="overlay",
            kb_mode="exclusive",
            anchor=["left", "right", "top", "bottom"],
            exclusivity="ignore",
            default_width=600,
            setup=lambda self: self.connect(
                "notify::visible", self.__on_visibility_change
            ),
            child=main_overlay,
        )

        # Custom ESC behaviour
        key_controller = Gtk.EventControllerKey()
        self.add_controller(key_controller)
        key_controller.connect("key-pressed", self.close_popup)

    def __update_layout_button_icon(self):
        current_layout = user_settings.interface.launcher.layout
        if current_layout == "grid":
            new_icon = "view_list"
        else:
            new_icon = "grid_view"

        # Remove the old button
        if self._layout_button.get_parent():
            self._layout_button.get_parent().remove(self._layout_button)

        # Rebuild the button with the new icon
        self._layout_button = NewButton(
            on_click=self.__toggle_layout,
            icon=new_icon,
            size="xs",
            type="text",
            vexpand=False,
            css_classes=["layout-toggle-button"],
        )

        # Re-add the button to the search container
        self._search_bar_container.append(self._layout_button)

    def __toggle_layout(self, *args):
        current_layout = user_settings.interface.launcher.layout
        if current_layout == "grid":
            user_settings.interface.launcher.layout = "list"
        else:
            user_settings.interface.launcher.layout = "grid"

        self.__update_layout_button_icon()
        self.__search()

    def _get_layout(self):
        return user_settings.interface.launcher.layout

    def refresh_pinned_apps_list(self):
        current_ids = tuple(app.id for app in get_pinned_apps("launcher"))
        if current_ids == self._pinned_ids:
            return
        self.__populate_pinned_apps_list()
        if self._browse_built:
            self.__apply_browse_visibility()

    def __populate_pinned_apps_list(self):
        while self._pinned_apps_container.get_last_child():
            self._pinned_apps_container.remove(
                self._pinned_apps_container.get_last_child()
            )

        pinned_apps = get_pinned_apps("launcher")
        self._pinned_ids = tuple(app.id for app in pinned_apps)

        if not pinned_apps:
            self._pinned_apps_container.set_halign("center")
            if self._pin_icon.get_parent() is None:
                self._pinned_apps_container.attach(self._pin_icon, 0, 0, 1, 1)
            if self._pin_hint_label.get_parent() is None:
                self._pinned_apps_container.attach(self._pin_hint_label, 0, 1, 1, 1)
            self._pinned_apps_container.visible = True
        else:
            self._pinned_apps_container.set_halign("start")
            if self._pin_icon.get_parent() is self._pinned_apps_container:
                self._pinned_apps_container.remove(self._pin_icon)
            if self._pin_hint_label.get_parent() is self._pinned_apps_container:
                self._pinned_apps_container.remove(self._pin_hint_label)
            self._pinned_apps_container.visible = True
            for i, app in enumerate(pinned_apps):
                item = self._pinned_item_cache.get(app.id)
                if item is None:
                    item = PinnedAppItem(app, self)
                    self._pinned_item_cache[app.id] = item
                col = i % 8
                row = i // 8
                self._pinned_apps_container.attach(item, col, row, 1, 1)

    def __ensure_browse_built(self) -> None:
        layout = self._get_layout()
        if self._browse_built and self._browse_layout == layout:
            return

        while self._browse_container.get_last_child():
            self._browse_container.remove(self._browse_container.get_last_child())

        self._browse_items.clear()
        self._browse_sorted_ids.clear()
        self._browse_layout_widget = None
        self._browse_last_pinned_ids = None

        sorted_apps = sorted(
            applications.apps,
            key=lambda app: ((app.name or "").casefold(), app.id or ""),
        )

        if layout == "list":
            container = widgets.Box(
                vertical=True,
                spacing=5,
                halign="fill",
                hexpand=True,
            )
            for app in sorted_apps:
                item = AppItem(app, self, layout="list")
                self._browse_items[app.id] = item
                self._browse_sorted_ids.append(app.id)
                container.append(item)
        else:  # grid layout
            container = widgets.Grid(
                column_spacing=0,
                row_spacing=0,
                halign="fill",
                hexpand=True,
            )
            for app in sorted_apps:
                self._browse_items[app.id] = AppItem(app, self, layout="grid")
                self._browse_sorted_ids.append(app.id)

        self._browse_layout_widget = container
        self._browse_layout = layout
        self._browse_built = True
        self._browse_container.append(container)
        self.__apply_browse_visibility()

    def __apply_browse_visibility(self) -> None:
        if not self._browse_built or self._browse_layout_widget is None:
            return

        pinned_ids = frozenset(app.id for app in get_pinned_apps("launcher"))
        if pinned_ids == self._browse_last_pinned_ids:
            return
        self._browse_last_pinned_ids = pinned_ids

        if self._browse_layout == "grid":
            grid = self._browse_layout_widget
            child = grid.get_first_child()
            while child is not None:
                next_child = child.get_next_sibling()
                grid.remove(child)
                child = next_child

            index = 0
            for app_id in self._browse_sorted_ids:
                if app_id in pinned_ids:
                    continue
                row = index // GRID_COLUMNS
                col = index % GRID_COLUMNS
                grid.attach(self._browse_items[app_id], col, row, 1, 1)
                index += 1
        else:
            for app_id in self._browse_sorted_ids:
                self._browse_items[app_id].visible = app_id not in pinned_ids

    def __populate_apps(
        self, apps: list[Application], featured_app: Application | None = None
    ) -> None:
        while self._search_container.get_last_child():
            self._search_container.remove(self._search_container.get_last_child())

        if not apps and not featured_app:
            return

        layout = self._get_layout()

        if featured_app:
            self._search_container.append(
                AppItem(featured_app, self, is_featured=True, layout=layout)
            )

        if layout == "list":
            for app in apps:
                self._search_container.append(AppItem(app, self, layout="list"))
        else:  # grid layout
            app_grid = widgets.Grid(
                column_spacing=0,
                row_spacing=0,
                halign="fill",
                hexpand=True,
            )
            self._search_container.append(app_grid)

            for i, app in enumerate(apps):
                row = i // GRID_COLUMNS
                col = i % GRID_COLUMNS
                app_grid.attach(AppItem(app, self, layout="grid"), col, row, 1, 1)

    def __search(self, *args) -> None:
        query = self._entry.text

        # Update visibility of the clear button and layout button based on query
        self._clear_button.visible = bool(query)
        self._layout_button.visible = bool(query)

        if query:
            self._pinned_revealer.set_reveal_child(False)
            self._scroll_revealer.set_reveal_child(True)
            self._browse_container.visible = False
            self._search_container.visible = True

            apps = applications.search(applications.apps, query)
            featured_app = apps[0] if apps else None
            remaining_apps = apps[1:] if apps else []
            self.__populate_apps(remaining_apps, featured_app)
        else:
            self._pinned_revealer.set_reveal_child(True)
            self._scroll_revealer.set_reveal_child(True)
            while self._search_container.get_last_child():
                self._search_container.remove(
                    self._search_container.get_last_child()
                )
            self._search_container.visible = False
            self.__ensure_browse_built()
            self._browse_container.visible = True

    def __clear_search(self, *args) -> None:
        self._entry.text = ""
        self._entry.grab_focus()
        self.__search()

    def __on_visibility_change(self, *args) -> None:
        if self.visible:
            self._entry.grab_focus()
            self._entry.set_position(-1)
            self.actual_launcher_content_box.add_css_class("open")
            if not self._entry.text:
                self.__search()
        else:
            if self._entry.text:
                self._entry.text = ""
            self.refresh_pinned_apps_list()

    def __on_accept(self, *args) -> None:
        if not self._entry.text:
            return
        first_child = self._search_container.get_first_child()
        if isinstance(first_child, AppItem):
            first_child.launch()
        elif isinstance(first_child, widgets.Grid):
            first_item_in_grid = first_child.get_child_at(0, 0)
            if isinstance(first_item_in_grid, AppItem):
                first_item_in_grid.launch()

    def close_launcher(self, *args):
        self.actual_launcher_content_box.remove_css_class("open")

        def set_invisible():
            self.set_visible(False)

        utils.Timeout(300, set_invisible)

    def close_popup(self, event_controller_key, keyval, keycode, state):
        if keyval == 65307:  # 65307 = ESC
            self.close_launcher()

    def toggle_window(self, *args):
        if not self.visible:
            self.set_visible(True)
        else:
            self.close_launcher()
