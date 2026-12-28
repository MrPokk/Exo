from gi.repository import GLib
from ignis import widgets
from ignis.window_manager import WindowManager
from modules.m3components import Button
from user_settings import user_settings
from .service import BluezService, battery_icon


window_manager = WindowManager.get_default()


class BluetoothPanel(widgets.RevealerWindow):
    def __init__(self):
        self.service = BluezService.get_default()
        self._error_timeout_id = None

        self.power_switch = widgets.Switch(
            active=self.service.powered,
            valign="center",
            halign="end",
        )
        self.power_switch.set_can_target(False)

        self.power_switch_button = widgets.Button(
            css_classes=["bluetooth-panel-switch"],
            valign="center",
            halign="end",
            on_click=self._on_power_clicked,
            child=self.power_switch,
        )

        header = widgets.Box(
            css_classes=["bluetooth-panel-header"],
            spacing=10,
            valign="center",
            child=[
                widgets.Label(
                    label="bluetooth",
                    css_classes=["m3-icon", "bluetooth-panel-icon"],
                ),
                widgets.Label(
                    label="Bluetooth",
                    css_classes=["bluetooth-panel-title"],
                    hexpand=True,
                    halign="start",
                ),
                self.power_switch_button,
            ],
        )

        self.error_label = widgets.Label(
            label="",
            css_classes=["bluetooth-panel-error"],
            wrap=True,
            visible=False,
            halign="start",
        )

        self.device_list = widgets.Box(
            vertical=True,
            spacing=2,
            css_classes=["bluetooth-device-list"],
        )
        self.scroll = widgets.Scroll(
            child=self.device_list,
            hscrollbar_policy="never",
            vscrollbar_policy="automatic",
            propagate_natural_height=True,
            max_content_height=320,
            visible=False,
        )

        self.scan_button = Button.button(
            icon="bluetooth_searching",
            label="Scan for devices",
            type="tonal",
            size="xs",
            hexpand=True,
            halign="fill",
            on_click=lambda *_: self._toggle_scan(),
        )

        card = widgets.Box(
            vertical=True,
            spacing=10,
            css_classes=["bluetooth-panel"],
            width_request=380,
            child=[
                header,
                self.error_label,
                self.scroll,
                self.scan_button,
            ],
        )

        revealer = widgets.Revealer(
            child=card,
            transition_type="crossfade",
            transition_duration=150,
        )

        self.panel_holder = widgets.Box(
            halign="end",
            valign="end",
            margin_bottom=50,
            margin_end=10,
            child=[revealer],
        )

        close_button = widgets.Button(
            vexpand=True,
            hexpand=True,
            can_focus=False,
            on_click=lambda x: window_manager.close_window("BluetoothPanel"),
        )

        main_overlay = widgets.Overlay(
            css_classes=["popup-close"],
            child=close_button,
            overlays=[self.panel_holder],
        )

        super().__init__(
            revealer=revealer,
            child=main_overlay,
            css_classes=["popup-close"],
            hide_on_close=True,
            visible=False,
            namespace="BluetoothPanel",
            popup=True,
            layer="overlay",
            kb_mode="on_demand",
            anchor=["left", "right", "top", "bottom"],
        )

        self.service.connect("notify::powered", self._on_service_changed)
        self.service.connect("notify::available", self._on_service_changed)
        self.service.connect("notify::discovering", self._on_service_changed)
        self.service.connect("notify::devices", self._on_service_changed)
        self.service.connect("operation-failed", self._on_operation_failed)
        self.connect("notify::visible", self._on_visible_changed)

        self.update_position()
        self.update_ui()

    def _on_service_changed(self, *args):
        self.update_ui()

    def _on_visible_changed(self, *args):
        if self.visible:
            self.update_position()
            self.update_ui()

    def _on_power_clicked(self, *args):
        new_active_state = not self.power_switch.active
        self.service.set_powered(new_active_state)
        self.power_switch.set_property("active", new_active_state)

    def _on_operation_failed(self, service, message):
        self.update_ui()
        self.error_label.set_label(message)
        self.error_label.set_visible(True)
        if self._error_timeout_id is not None:
            GLib.source_remove(self._error_timeout_id)
        self._error_timeout_id = GLib.timeout_add_seconds(5, self._hide_error)

    def _hide_error(self):
        self._error_timeout_id = None
        self.error_label.set_visible(False)
        return False

    def _toggle_scan(self):
        if self.service.discovering:
            self.service.stop_discovery()
        else:
            self.service.start_discovery()

    def update_position(self):
        modules = user_settings.interface.modules
        bar = (
            user_settings.interface.bar
            if modules.bar_id.systeminfotray == 0
            else user_settings.interface.bar2
        )
        side = bar.side
        location = modules.location.systeminfotray

        halign = "end"
        valign = "end"
        margin_top = 0
        margin_bottom = 0
        margin_left = 0
        margin_right = 0

        if side == "bottom":
            valign = "end"
            margin_bottom = 8
        elif side == "top":
            valign = "start"
            margin_top = 8
        elif side == "left":
            halign = "start"
            margin_left = 8
        elif side == "right":
            halign = "end"
            margin_right = 8

        if side in ("top", "bottom"):
            if location == 0:
                halign = "start"
                margin_left = 4
            elif location == 1:
                halign = "center"
            else:
                halign = "end"
                margin_right = 4
        else:
            if location == 0:
                valign = "start"
                margin_top = 10
            elif location == 1:
                valign = "center"
            else:
                valign = "end"
                margin_bottom = 10

        self.panel_holder.set_property("halign", halign)
        self.panel_holder.set_property("valign", valign)
        self.panel_holder.set_margin_top(margin_top)
        self.panel_holder.set_margin_bottom(margin_bottom)
        self.panel_holder.set_margin_start(margin_left)
        self.panel_holder.set_margin_end(margin_right)

    def update_ui(self, *args):
        if self.power_switch.active != self.service.powered:
            self.power_switch.set_property("active", self.service.powered)
        self.power_switch.set_sensitive(self.service.available)

        if not self.service.available:
            self.scan_button.set_visible(False)
            self.scroll.set_visible(True)
            self._set_message("No Bluetooth adapter found.")
            return

        self.scan_button.set_visible(True)
        if self.service.discovering:
            self.scan_button.set_label("Stop scanning")
            self.scan_button.set_icon("stop")
        else:
            self.scan_button.set_label("Scan for devices")
            self.scan_button.set_icon("bluetooth_searching")

        if not self.service.powered:
            self.scroll.set_visible(True)
            self._set_message("Bluetooth is off.")
            return

        devices = self.service.devices
        if not devices:
            self.scroll.set_visible(True)
            self._set_message("No devices found.")
            return

        self.scroll.set_visible(True)
        for child in list(self.device_list.child):
            self.device_list.remove(child)

        for device in devices:
            self.device_list.append(self._create_device_row(device))

    def _set_message(self, text):
        for child in list(self.device_list.child):
            self.device_list.remove(child)
        self.device_list.append(
            widgets.Label(
                label=text,
                css_classes=["bluetooth-panel-message"],
                hexpand=True,
                halign="center",
                margin_top=16,
                margin_bottom=16,
            )
        )

    def _create_device_row(self, device):
        name_label = widgets.Label(
            label=device.alias,
            css_classes=["bluetooth-device-name"],
            halign="start",
            hexpand=True,
            ellipsize="end",
            max_width_chars=20,
            tooltip_text=device.alias,
        )

        status_box = widgets.Box(spacing=6, halign="start", valign="center")
        status_box.append(
            widgets.Label(
                label="Connected" if device.connected else "Not connected",
                css_classes=[
                    "bluetooth-device-status",
                    "connected" if device.connected else "disconnected",
                ],
            )
        )
        if device.battery >= 0:
            status_box.append(
                widgets.Label(
                    label="·",
                    css_classes=["bluetooth-device-separator"],
                )
            )
            status_box.append(
                widgets.Label(
                    label=battery_icon(device.battery),
                    css_classes=["m3-icon", "bluetooth-battery-icon"],
                )
            )
            status_box.append(
                widgets.Label(
                    label=f"{device.battery}%",
                    css_classes=["bluetooth-battery-label"],
                )
            )

        text_box = widgets.Box(
            vertical=True,
            spacing=1,
            hexpand=True,
            valign="center",
            child=[name_label, status_box],
        )

        if device.connected:
            action_button = Button.button(
                label="Disconnect",
                type="tonal",
                size="xs",
                width_request=116,
                height_request=34,
                valign="center",
                on_click=lambda *_, d=device: self.service.disconnect_device(d),
            )
        else:
            action_button = Button.button(
                label="Connect",
                type="filled",
                size="xs",
                width_request=116,
                height_request=34,
                valign="center",
                on_click=lambda *_, d=device: self.service.connect_device(d),
            )

        return widgets.Box(
            css_classes=["bluetooth-device-row"],
            spacing=10,
            valign="center",
            child=[
                widgets.Label(
                    label=device.icon_name,
                    css_classes=["m3-icon", "bluetooth-device-icon"],
                    valign="center",
                ),
                text_box,
                action_button,
            ],
        )
