from i18n import tr
from ignis import widgets
from modules.bluetooth import BluezService, battery_icon
from modules.m3components import Button
from modules.settings.widgets import CategoryLabel, SettingsRow, SwitchRow
from scripts import send_notification


class BluetoothTab(widgets.Box):
    def __init__(self):
        self.bluetooth_service = BluezService.get_default()

        if not self.bluetooth_service.available:
            super().__init__(
                vertical=True,
                spacing=20,
                css_classes=["settings-body"],
                hexpand=False,
                halign="center",
                width_request=800,
                child=[
                    widgets.Label(
                        label=tr('text.no_bluetooth_found'), halign="center", vexpand=True
                    )
                ],
            )
            return

        super().__init__(
            vertical=True,
            spacing=8,
            css_classes=["settings-body"],
            hexpand=False,
            halign="center",
            width_request=800,
        )

        self.adapter_category = self.create_adapter_category()
        self.device_category = self.create_device_category()

        self.append(self.adapter_category)
        self.append(widgets.Separator())
        self.append(self.device_category)

        self.scan_button = Button.button(
            icon="bluetooth_searching",
            label=tr('text.scan_for_devices.bluetooth'),
            on_click=lambda x: self._toggle_scan(),
        )
        self.append(widgets.Separator())
        self.append(
            SettingsRow(
                title=tr('text.scan_for_devices.bluetooth'),
                description=tr('text.actively_search_for_new_bluetooth_devices_in_your_vicinity'),
                child=[self.scan_button],
            )
        )
        self.append(widgets.Separator())

        self.bluetooth_service.connect("notify::powered", self._on_property_changed)
        self.bluetooth_service.connect("notify::devices", self._on_property_changed)
        self.bluetooth_service.connect(
            "notify::discovering", self._on_property_changed
        )
        self.bluetooth_service.connect("notify::available", self._on_property_changed)
        self.bluetooth_service.connect("operation-failed", self._on_operation_failed)

        self.update_ui()

    def _on_property_changed(self, *args):
        self.update_ui()

    def _on_operation_failed(self, service, message):
        self.update_ui()
        send_notification(tr('text.bluetooth'), message)

    def _toggle_scan(self):
        if self.bluetooth_service.discovering:
            self.bluetooth_service.stop_discovery()
        else:
            self.bluetooth_service.start_discovery()

    def update_ui(self, *args):
        if not self.bluetooth_service.available:
            return

        self.powered_switch_row.set_switch_active(self.bluetooth_service.powered)

        if self.bluetooth_service.discovering:
            self.scan_button.set_icon("stop")
            self.scan_button.set_label(tr('text.stop_scanning.bluetooth'))
        else:
            self.scan_button.set_icon("bluetooth_searching")
            self.scan_button.set_label(tr('text.scan_for_devices.bluetooth'))

        for child in list(self.device_list_box.child):
            self.device_list_box.remove(child)

        if self.bluetooth_service.powered:
            found_devices = self.bluetooth_service.devices
            if not found_devices:
                self.device_list_box.append(
                    widgets.Label(
                        label=tr('text.no_devices_found'),
                        halign="center",
                        vexpand=True,
                        css_classes=["no-devices-label"],
                    )
                )
            else:
                for device in found_devices:
                    self.device_list_box.append(self.create_device_row(device))
        else:
            self.device_list_box.append(
                widgets.Label(
                    label=tr('text.bluetooth_is_off'),
                    halign="center",
                    vexpand=True,
                )
            )

    def create_device_row(self, device):
        row_content = widgets.Box(
            spacing=10, halign="fill", hexpand=True, valign="center"
        )

        icon = widgets.Label(
            label=device.icon_name,
            css_classes=["material-symbols", "icon-label"],
            margin_start=10,
        )
        alias_label = widgets.Label(
            label=device.alias,
            hexpand=True,
            halign="start",
            ellipsize="end",
            max_width_chars=24,
            tooltip_text=device.alias,
        )

        row_content.append(icon)
        row_content.append(alias_label)

        if device.battery >= 0:
            battery_box = widgets.Box(
                spacing=4, valign="center", css_classes=["bluetooth-battery-box"]
            )
            battery_box.append(
                widgets.Label(
                    label=battery_icon(device.battery),
                    css_classes=["material-symbols", "bluetooth-battery-icon"],
                )
            )
            battery_box.append(
                widgets.Label(
                    label=f"{device.battery}%",
                    css_classes=["bluetooth-battery-label"],
                )
            )
            row_content.append(battery_box)

        if device.connected:
            row_content.append(
                widgets.Label(
                    label=tr('text.connected'),
                    css_classes=["connected-status-label"],
                )
            )
            action_button = Button.button(
                label=tr('text.disconnect'),
                type="tonal",
                size="xs",

                valign="center",
                on_click=lambda *_, d=device: self.bluetooth_service.disconnect_device(
                    d
                ),
            )
        else:
            row_content.append(
                widgets.Label(
                    label=tr('text.not_connected.bluetooth'),
                    css_classes=["status-label"],
                )
            )
            action_button = Button.button(
                label=tr('text.connect'),
                type="filled",
                size="xs",

                valign="center",
                on_click=lambda *_, d=device: self.bluetooth_service.connect_device(d),
            )

        row_content.append(action_button)

        return widgets.Box(
            css_classes=["network-row"],
            hexpand=True,
            halign="fill",
            child=[row_content],
        )

    def create_adapter_category(self):
        box = widgets.Box(css_classes=["settings-category"], vertical=True, spacing=0)
        box.append(CategoryLabel(tr('text.bluetooth_adapter')))

        self.powered_switch_row = SwitchRow(
            title=tr('text.bluetooth'),
            description=tr('text.toggle_the_bluetooth_adapter_on_or_off'),
            active=self.bluetooth_service.powered,
            on_change=lambda x, active: setattr(
                self.bluetooth_service, "powered", active
            ),
        )
        box.append(self.powered_switch_row)

        return box

    def create_device_category(self):
        box = widgets.Box(css_classes=["settings-category"], vertical=True, spacing=0)
        box.append(CategoryLabel(tr('text.devices')))

        self.device_list_box = widgets.Box(
            vertical=True, spacing=5, css_classes=["network-list-container"]
        )
        box.append(
            SettingsRow(
                title=tr('text.paired_discovered_devices'),
                description=tr('text.select_a_device_to_connect'),
                vertical=True,
                child=[self.device_list_box],
            )
        )

        return box
