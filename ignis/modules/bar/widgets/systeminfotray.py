import asyncio
from ignis import widgets
from ignis.services.system_tray import SystemTrayService, SystemTrayItem
from ignis.services.network import NetworkService
from ignis.services.audio import AudioService
from ignis.services.backlight import BacklightService
from ignis.window_manager import WindowManager
from gi.repository import Gtk
from user_settings import user_settings
from modules.bluetooth import BluezService
from .battery import Battery

window_manager = WindowManager.get_default()
system_tray = SystemTrayService.get_default()


class TrayItem(widgets.Button):
    __gtype_name__ = "TrayItem"
    menu = None

    def __init__(self, item: SystemTrayItem, on_removed_callback=None):
        if item.menu:
            menu = item.menu.copy()
        else:
            menu = None

        def on_item_removed(x):
            if on_removed_callback:
                on_removed_callback()
            self.unparent()

        super().__init__(
            child=widgets.Box(
                child=[
                    widgets.Icon(
                        image=item.bind("icon"),
                        pixel_size=16,
                        css_classes=["tray-icon"],
                    ),
                    menu,
                ]
            ),
            tooltip_text=item.bind("tooltip"),
            on_click=lambda _: asyncio.create_task(item.activate_async()),
            setup=lambda self: item.connect("removed", on_item_removed),
            on_right_click=lambda _: menu.popup() if menu else None,
            css_classes=["tray-item", "unset"],
            halign="center",
            valign="center",
        )


class Tray(widgets.Box):
    __gtype_name__ = "Tray"

    def __init__(self):
        self.container = widgets.Box(
            css_classes=["tray"],
        )

        self.__setup()

    def __setup(self):
        self.update_layout()
        self.update_visibility()

        system_tray.connect("added", self.handle_added)

        for item in system_tray.items:
            self.container.append(
                TrayItem(item, on_removed_callback=self.handle_item_removed)
            )

    def update_layout(self):
        bar = (
            user_settings.interface.bar
            if user_settings.interface.modules.bar_id.systeminfotray == 0
            else user_settings.interface.bar2
        )
        is_vertical = bar.vertical

        self.container.set_vertical(is_vertical)

        if is_vertical:
            self.container.set_hexpand(False)
            self.container.set_vexpand(True)
            self.container.set_spacing(0)
        else:
            self.container.set_hexpand(True)
            self.container.set_vexpand(False)
            self.container.set_spacing(10)

    def update_visibility(self):
        self.container.set_visible(len(system_tray.items) > 0)

    def handle_added(self, _, item):
        self.container.append(
            TrayItem(item, on_removed_callback=self.handle_item_removed)
        )
        self.update_visibility()

    def handle_item_removed(self):
        self.update_visibility()

    def widget(self):
        return self.container


class SystemInfoTray:
    def __init__(self):
        self.tray_widget = Tray()
        self.battery_widget = Battery()

        self.network_service = NetworkService.get_default()
        self.bluetooth_service = BluezService.get_default()
        self.audio_service = AudioService.get_default()
        self.backlight_service = BacklightService.get_default()

        self.main_container = widgets.Box(css_classes=["system-info-tray"])
        self.controls = widgets.Box(css_classes=["system-info-tray-container"])

        self.wifi = widgets.Label(label=None, css_classes=["icon"])
        self.bluetooth = widgets.Label(label=None, css_classes=["icon"])

        self.wifi_button = widgets.Button(
            child=self.wifi,
            css_classes=["tray-icon-button"],
            on_click=lambda x: self._toggle_quick_center(),
        )
        self.bluetooth_button = widgets.Button(
            child=self.bluetooth,
            css_classes=["tray-icon-button"],
            on_click=lambda x: self._toggle_bluetooth_panel(),
        )

        self.audio_container = widgets.EventBox(
            on_click=self._toggle_quick_center,
            on_right_click=self._toggle_audio_mute,
            on_middle_click=self._toggle_audio_mute,
            on_scroll_up=self._on_audio_scroll_up,
            on_scroll_down=self._on_audio_scroll_down,
            halign="center",
            valign="center",
        )
        self.audio = widgets.Label(
            label=None, halign="center", valign="fill", css_classes=["icon"]
        )
        self.audio_container.append(self.audio)

        self.brightness_container = widgets.EventBox(
            on_scroll_up=self._on_brightness_scroll_up,
            on_scroll_down=self._on_brightness_scroll_down,
            halign="center",
            valign="center",
            visible=self.backlight_service.available,
        )
        self.brightness = widgets.Label(
            label="brightness_6", halign="center", valign="fill", css_classes=["icon"]
        )
        self.brightness_container.append(self.brightness)

        self.battery_container = widgets.EventBox(
            on_click=self._toggle_quick_center,
            halign="center",
            valign="center",
            visible=False,
            child=[self.battery_widget.widget()],
        )
        self.battery_widget.container.connect(
            "notify::visible", self._sync_battery_visibility
        )

        self.main_container.append(self.tray_widget.widget())
        self.main_container.append(self.controls)

        self.controls.append(self.wifi_button)
        self.controls.append(self.bluetooth_button)
        self.controls.append(self.audio_container)
        self.controls.append(self.brightness_container)
        self.controls.append(self.battery_container)

        self.network_service.wifi.connect("notify::is-connected", self._update_ui)
        self.network_service.ethernet.connect("notify::is-connected", self._update_ui)
        self.network_service.vpn.connect("notify::is-connected", self._update_ui)

        self.bluetooth_service.connect("notify::powered", self._update_ui)
        self.bluetooth_service.connect("notify::available", self._update_ui)
        self.bluetooth_service.connect(
            "notify::connected-devices", self._update_ui
        )
        self.bluetooth_service.connect("notify::devices", self._update_ui)

        self.audio_service.speaker.connect("notify::is-muted", self._update_ui)
        self.audio_service.speaker.connect("notify::volume", self._update_ui)

        self.backlight_service.connect("notify::brightness", self._update_ui)
        self.backlight_service.connect("notify::available", self._update_ui)

        self.update_layout()

    def _toggle_quick_center(self, *args):
        panel = window_manager.get_window("BluetoothPanel")
        if panel.visible:
            window_manager.close_window("BluetoothPanel")
        window_manager.toggle_window("QuickCenter")

    def _toggle_bluetooth_panel(self, *args):
        panel = window_manager.get_window("BluetoothPanel")
        if panel.visible:
            window_manager.close_window("BluetoothPanel")
        else:
            window_manager.close_window("QuickCenter")
            window_manager.open_window("BluetoothPanel")

    def _sync_battery_visibility(self, *args):
        self.battery_container.set_visible(self.battery_widget.container.get_visible())

    def _toggle_audio_mute(self, widget=None):
        self.audio_service.speaker.is_muted = not self.audio_service.speaker.is_muted

    def _on_audio_scroll_up(self, widget):
        current_volume = self.audio_service.speaker.volume
        new_volume = current_volume - 5
        new_volume = max(0, min(100, new_volume))
        self.audio_service.speaker.volume = new_volume

    def _on_audio_scroll_down(self, widget):
        current_volume = self.audio_service.speaker.volume
        new_volume = current_volume + 5
        new_volume = max(0, min(100, new_volume))
        self.audio_service.speaker.volume = new_volume

    def _set_brightness_percent(self, percent):
        percent = max(1, min(100, percent))
        max_brightness = self.backlight_service.max_brightness
        if max_brightness <= 0:
            return
        self.backlight_service.brightness = max(
            1, int(percent / 100 * max_brightness)
        )

    def _on_brightness_scroll_up(self, widget):
        max_brightness = self.backlight_service.max_brightness
        if not self.backlight_service.available or max_brightness <= 0:
            return
        current = round(self.backlight_service.brightness / max_brightness * 100)
        self._set_brightness_percent(current + 5)

    def _on_brightness_scroll_down(self, widget):
        max_brightness = self.backlight_service.max_brightness
        if not self.backlight_service.available or max_brightness <= 0:
            return
        current = round(self.backlight_service.brightness / max_brightness * 100)
        self._set_brightness_percent(current - 5)

    def update_layout(self):
        bar = (
            user_settings.interface.bar
            if user_settings.interface.modules.bar_id.systeminfotray == 0
            else user_settings.interface.bar2
        )
        is_vertical = bar.vertical

        if is_vertical:
            self.main_container.set_spacing(5)
            self.main_container.set_halign("fill")
            self.main_container.set_valign("center")
            self.main_container.set_hexpand(True)
            self.main_container.set_vexpand(False)
            self.main_container.set_vertical(True)
            self.controls.set_vertical(True)
            self.controls.set_spacing(5)
        else:
            self.main_container.set_spacing(10)
            self.main_container.set_halign("center")
            self.main_container.set_valign("fill")
            self.main_container.set_hexpand(False)
            self.main_container.set_vexpand(True)
            self.main_container.set_vertical(False)
            self.controls.set_vertical(False)
            self.controls.set_spacing(10)

        self.tray_widget.update_layout()
        self.battery_widget.update_layout()
        self._update_ui()

    def _update_ui(self, *args):
        network = self.network_service.wifi
        ethernet = self.network_service.ethernet
        if ethernet.is_connected:
            self.wifi.set_visible(True)
            self.wifi.set_label("settings_ethernet")
        elif network.enabled:
            self.wifi.set_visible(True)
            if network.is_connected and network.devices and network.devices[0].ap:
                strength = network.devices[0].ap.strength
                if strength >= 75:
                    self.wifi.set_label("signal_wifi_4_bar")
                elif strength >= 50:
                    self.wifi.set_label("network_wifi_3_bar")
                elif strength >= 25:
                    self.wifi.set_label("network_wifi_2_bar")
                elif strength > 0:
                    self.wifi.set_label("network_wifi_1_bar")
                else:
                    self.wifi.set_label("signal_wifi_0_bar")
            else:
                self.wifi.set_label("signal_wifi_off")
        else:
            self.wifi.set_visible(False)

        if self.bluetooth_service.available:
            self.bluetooth_button.set_visible(True)
            if self.bluetooth_service.powered:
                if len(self.bluetooth_service.connected_devices) > 0:
                    self.bluetooth.set_label("bluetooth_connected")
                else:
                    self.bluetooth.set_label("bluetooth")
            else:
                self.bluetooth.set_label("bluetooth_disabled")
        else:
            self.bluetooth_button.set_visible(False)

        if self.audio_service.speaker.is_muted:
            self.audio.set_label("volume_off")
        else:
            if self.audio_service.speaker.volume < 33:
                self.audio.set_label("volume_mute")
            elif self.audio_service.speaker.volume < 67:
                self.audio.set_label("volume_down")
            else:
                self.audio.set_label("volume_up")

        self.brightness_container.set_visible(self.backlight_service.available)
        if self.backlight_service.available:
            max_brightness = self.backlight_service.max_brightness
            if max_brightness > 0:
                percent = round(
                    self.backlight_service.brightness / max_brightness * 100
                )
                self.brightness_container.set_tooltip_text(f"{percent}%")

    def widget(self):
        return self.main_container
