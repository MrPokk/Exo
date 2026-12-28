from i18n import tr
from gi.repository import Gio, GLib
from ignis.base_service import BaseService
from ignis.gobject import IgnisGObject, IgnisProperty, IgnisSignal
from loguru import logger


BLUEZ_SERVICE = "org.bluez"
OBJECT_MANAGER_IFACE = "org.freedesktop.DBus.ObjectManager"
PROPERTIES_IFACE = "org.freedesktop.DBus.Properties"
ADAPTER_IFACE = "org.bluez.Adapter1"
DEVICE_IFACE = "org.bluez.Device1"
BATTERY_IFACE = "org.bluez.Battery1"

SCAN_TIMEOUT_SECONDS = 15

ERROR_MESSAGES = {
    "br-connection-page-timeout": tr('text.connection_timed_out'),
    "br-connection-create-socket": tr('text.cannot_open_connection'),
    "AuthenticationFailed": tr('text.authentication_failed'),
    "AuthenticationRejected": tr('text.authentication_rejected'),
    "AuthenticationCanceled": tr('text.authentication_cancelled'),
    "NotReady": tr('text.bluetooth_is_not_ready'),
    "NotAvailable": tr('text.bluetooth_adapter_is_unavailable'),
}


def format_error_message(message: str) -> str:
    short = message.rsplit(": ", 1)[-1] if ": " in message else message
    return ERROR_MESSAGES.get(short, short)


def material_icon_for_device(bluez_icon: str, device_class: int = 0) -> str:
    icon = (bluez_icon or "").lower()
    if "headset" in icon or "headphone" in icon:
        return "headphones"
    if "speaker" in icon or "audio-card" in icon or "audio" in icon:
        return "speaker"
    if "keyboard" in icon:
        return "keyboard"
    if "mouse" in icon:
        return "mouse"
    if "gaming" in icon or "joystick" in icon or "gamepad" in icon:
        return "sports_esports"
    if "phone" in icon:
        return "phone_android"
    if "camera" in icon:
        return "photo_camera"
    if "computer" in icon:
        return "computer"

    major = (device_class >> 8) & 0x1F
    if major == 1:
        return "computer"
    if major == 2:
        return "phone_android"
    if major == 4:
        return "speaker"
    if major == 5:
        return "keyboard"
    return "bluetooth"


def battery_icon(level: int) -> str:
    if level >= 100:
        return "battery_android_full"
    if level >= 96:
        return "battery_android_6"
    if level >= 81:
        return "battery_android_5"
    if level >= 61:
        return "battery_android_4"
    if level >= 41:
        return "battery_android_3"
    if level >= 26:
        return "battery_android_2"
    if level >= 11:
        return "battery_android_1"
    return "battery_android_0"


class BluezDevice(IgnisGObject):
    def __init__(self, path: str, props: dict, battery: int | None = None) -> None:
        super().__init__()

        self._path = path
        self._address = props.get("Address", "")
        self._alias = props.get("Alias") or props.get("Name") or self._address
        self._name = props.get("Name") or self._alias
        self._bluez_icon = props.get("Icon", "")
        self._connected = bool(props.get("Connected", False))
        self._paired = bool(props.get("Paired", False))
        self._trusted = bool(props.get("Trusted", False))
        self._device_class = int(props.get("Class", 0) or 0)
        self._battery = int(battery) if battery is not None else -1

    def apply_props(self, changed: dict) -> None:
        if "Alias" in changed:
            self._alias = changed["Alias"] or self._name or self._address
        if "Name" in changed:
            self._name = changed["Name"] or self._alias
        if "Icon" in changed:
            self._bluez_icon = changed["Icon"] or ""
        if "Connected" in changed:
            self._connected = bool(changed["Connected"])
        if "Paired" in changed:
            self._paired = bool(changed["Paired"])
        if "Trusted" in changed:
            self._trusted = bool(changed["Trusted"])
        if "Class" in changed:
            self._device_class = int(changed["Class"] or 0)

    def update_battery(self, percentage: int | None) -> None:
        self._battery = int(percentage) if percentage is not None else -1

    @IgnisProperty
    def path(self) -> str:
        return self._path

    @IgnisProperty
    def address(self) -> str:
        return self._address

    @IgnisProperty
    def alias(self) -> str:
        return self._alias

    @IgnisProperty
    def name(self) -> str:
        return self._name

    @IgnisProperty
    def bluez_icon(self) -> str:
        return self._bluez_icon

    @IgnisProperty
    def icon_name(self) -> str:
        return material_icon_for_device(self._bluez_icon, self._device_class)

    @IgnisProperty
    def connected(self) -> bool:
        return self._connected

    @IgnisProperty
    def paired(self) -> bool:
        return self._paired

    @IgnisProperty
    def trusted(self) -> bool:
        return self._trusted

    @IgnisProperty
    def battery(self) -> int:
        """Battery percentage or -1 when the device does not report it."""
        return self._battery


class BluezService(BaseService):
    """Bluetooth service talking directly to BlueZ over the system D-Bus."""

    def __init__(self) -> None:
        super().__init__()

        self._bus = None
        self._adapter_path: str | None = None
        self._powered = False
        self._discovering = False
        self._devices: dict[str, BluezDevice] = {}
        self._scan_timeout_id: int | None = None
        self._watcher_id: int | None = None

        try:
            self._bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except GLib.Error as error:
            logger.error(f"Bluetooth: cannot connect to the system bus: {error.message}")
            return

        self._bus.signal_subscribe(
            BLUEZ_SERVICE,
            PROPERTIES_IFACE,
            "PropertiesChanged",
            None,
            None,
            Gio.DBusSignalFlags.NONE,
            self._on_properties_changed,
        )
        self._bus.signal_subscribe(
            BLUEZ_SERVICE,
            OBJECT_MANAGER_IFACE,
            "InterfacesAdded",
            None,
            None,
            Gio.DBusSignalFlags.NONE,
            self._on_interfaces_added,
        )
        self._bus.signal_subscribe(
            BLUEZ_SERVICE,
            OBJECT_MANAGER_IFACE,
            "InterfacesRemoved",
            None,
            None,
            Gio.DBusSignalFlags.NONE,
            self._on_interfaces_removed,
        )
        self._watcher_id = Gio.bus_watch_name_on_connection(
            self._bus,
            BLUEZ_SERVICE,
            Gio.BusNameWatcherFlags.NONE,
            self._on_bluez_appeared,
            self._on_bluez_vanished,
        )
        self._refresh()

    @IgnisSignal
    def operation_failed(self, message: str):
        pass

    @IgnisProperty
    def available(self) -> bool:
        return self._adapter_path is not None

    @IgnisProperty
    def powered(self) -> bool:
        return self._powered

    @powered.setter
    def powered(self, value: bool) -> None:
        if not self._adapter_path:
            return
        self._set_property(
            self._adapter_path, ADAPTER_IFACE, "Powered", GLib.Variant("b", bool(value))
        )

    @IgnisProperty
    def discovering(self) -> bool:
        return self._discovering

    @IgnisProperty
    def devices(self) -> list[BluezDevice]:
        return sorted(
            self._devices.values(),
            key=lambda device: (
                not device.connected,
                not device.paired,
                device.alias.lower(),
            ),
        )

    @IgnisProperty
    def connected_devices(self) -> list[BluezDevice]:
        return [device for device in self._devices.values() if device.connected]

    def connect_device(self, device: BluezDevice) -> None:
        if device.paired:
            self._call(device.path, DEVICE_IFACE, "Connect", None)
        else:
            self._call(device.path, DEVICE_IFACE, "Pair", None, next_method="Connect")

    def disconnect_device(self, device: BluezDevice) -> None:
        self._call(device.path, DEVICE_IFACE, "Disconnect", None)

    def start_discovery(self) -> None:
        if not self._adapter_path or not self._powered:
            return
        self._call(
            self._adapter_path,
            ADAPTER_IFACE,
            "SetDiscoveryFilter",
            GLib.Variant("(a{sv})", ({"Transport": GLib.Variant("s", "auto")},)),
            next_method="StartDiscovery",
            next_interface=ADAPTER_IFACE,
            next_path=self._adapter_path,
        )

    def stop_discovery(self) -> None:
        self._clear_scan_timeout()
        if not self._adapter_path:
            return
        if self._discovering:
            self._call(self._adapter_path, ADAPTER_IFACE, "StopDiscovery", None)

    def _on_bluez_appeared(self, connection, name, owner) -> None:
        self._refresh()

    def _on_bluez_vanished(self, connection, name) -> None:
        self._adapter_path = None
        self._powered = False
        self._discovering = False
        self._devices = {}
        self._clear_scan_timeout()
        self.notify_list("available", "powered", "discovering", "devices", "connected-devices")

    def _refresh(self) -> None:
        if not self._bus:
            return
        try:
            reply = self._bus.call_sync(
                BLUEZ_SERVICE,
                "/",
                OBJECT_MANAGER_IFACE,
                "GetManagedObjects",
                None,
                None,
                Gio.DBusCallFlags.NONE,
                3000,
                None,
            )
        except GLib.Error as error:
            logger.warning(f"Bluetooth: GetManagedObjects failed: {error.message}")
            return

        objects = reply.unpack()[0]
        self._apply_objects(objects)

    def _apply_objects(self, objects: dict) -> None:
        adapter_path = None
        adapter_props = {}

        new_devices: dict[str, BluezDevice] = {}
        for path, interfaces in objects.items():
            if ADAPTER_IFACE in interfaces:
                adapter_path = path
                adapter_props = interfaces[ADAPTER_IFACE]
            if DEVICE_IFACE in interfaces:
                props = interfaces[DEVICE_IFACE]
                battery = interfaces.get(BATTERY_IFACE, {}).get("Percentage")
                old_device = self._devices.get(path)
                if old_device is None:
                    device = BluezDevice(path, props, battery)
                else:
                    old_device.apply_props(props)
                    old_device.update_battery(battery)
                    device = old_device
                new_devices[path] = device

        self._adapter_path = adapter_path
        self._powered = bool(adapter_props.get("Powered", False))
        self._discovering = bool(adapter_props.get("Discovering", False))
        self._devices = new_devices
        if self._discovering:
            self._schedule_scan_timeout()
        else:
            self._clear_scan_timeout()

        self.notify_list(
            "available",
            "powered",
            "discovering",
            "devices",
            "connected-devices",
        )

    def _on_properties_changed(
        self, connection, sender, path, interface_name, signal_name, parameters
    ) -> None:
        iface, changed, _invalidated = parameters.unpack()

        if iface == ADAPTER_IFACE and path == self._adapter_path:
            if "Powered" in changed:
                self._powered = bool(changed["Powered"])
                if not self._powered:
                    self._clear_scan_timeout()
                self.notify("powered")
            if "Discovering" in changed:
                self._discovering = bool(changed["Discovering"])
                if self._discovering:
                    self._schedule_scan_timeout()
                else:
                    self._clear_scan_timeout()
                self.notify("discovering")
        elif iface == DEVICE_IFACE:
            device = self._devices.get(path)
            if device is None:
                return
            was_connected = device.connected
            device.apply_props(changed)
            self.notify("devices")
            if was_connected != device.connected:
                self.notify("connected-devices")
        elif iface == BATTERY_IFACE:
            device = self._devices.get(path)
            if device is not None and "Percentage" in changed:
                device.update_battery(changed["Percentage"])
                self.notify("devices")

    def _on_interfaces_added(
        self, connection, sender, path, interface_name, signal_name, parameters
    ) -> None:
        object_path, interfaces = parameters.unpack()

        if ADAPTER_IFACE in interfaces:
            if self._adapter_path is None:
                self._refresh()
            return

        if DEVICE_IFACE in interfaces:
            props = interfaces[DEVICE_IFACE]
            battery = interfaces.get(BATTERY_IFACE, {}).get("Percentage")
            device = self._devices.get(object_path)
            if device is None:
                device = BluezDevice(object_path, props, battery)
                self._devices[object_path] = device
            else:
                device.apply_props(props)
                device.update_battery(battery)
            self.notify("devices")
            self.notify("connected-devices")
        elif BATTERY_IFACE in interfaces:
            device = self._devices.get(object_path)
            if device is not None:
                device.update_battery(interfaces[BATTERY_IFACE].get("Percentage"))
                self.notify("devices")

    def _on_interfaces_removed(
        self, connection, sender, path, interface_name, signal_name, parameters
    ) -> None:
        object_path, interfaces = parameters.unpack()

        if ADAPTER_IFACE in interfaces:
            self._adapter_path = None
            self._powered = False
            self._discovering = False
            self._clear_scan_timeout()
            self.notify_list("available", "powered", "discovering")
            return

        if DEVICE_IFACE in interfaces:
            if self._devices.pop(object_path, None) is not None:
                self.notify("devices")
                self.notify("connected-devices")
        elif BATTERY_IFACE in interfaces:
            device = self._devices.get(object_path)
            if device is not None:
                device.update_battery(None)
                self.notify("devices")

    def _schedule_scan_timeout(self) -> None:
        self._clear_scan_timeout()
        self._scan_timeout_id = GLib.timeout_add_seconds(
            SCAN_TIMEOUT_SECONDS, self._on_scan_timeout
        )

    def _clear_scan_timeout(self) -> None:
        if self._scan_timeout_id is not None:
            GLib.source_remove(self._scan_timeout_id)
            self._scan_timeout_id = None

    def _on_scan_timeout(self) -> bool:
        self._scan_timeout_id = None
        if self._adapter_path and self._discovering:
            self._call(self._adapter_path, ADAPTER_IFACE, "StopDiscovery", None)
        return False

    def _set_property(self, path: str, interface: str, name: str, value: GLib.Variant) -> None:
        params = GLib.Variant("(ssv)", (interface, name, value))
        self._call(path, PROPERTIES_IFACE, "Set", params)

    def _call(
        self,
        path: str,
        interface: str,
        method: str,
        params: GLib.Variant | None,
        next_method: str | None = None,
        next_interface: str | None = None,
        next_path: str | None = None,
    ) -> None:
        if not self._bus:
            return

        def on_done(connection, result, _data):
            try:
                connection.call_finish(result)
            except GLib.Error as error:
                if (
                    method == "StopDiscovery"
                    and "No discovery started" in error.message
                ):
                    return
                if "org.bluez.Error.InProgress" in error.message:
                    logger.info(f"Bluetooth: {method} already in progress")
                    return
                logger.warning(f"Bluetooth: {method} failed: {error.message}")
                self.emit("operation-failed", format_error_message(error.message))
                return
            if next_method:
                self._call(
                    next_path or path,
                    next_interface or interface,
                    next_method,
                    None,
                )

        try:
            self._bus.call(
                BLUEZ_SERVICE,
                path,
                interface,
                method,
                params,
                None,
                Gio.DBusCallFlags.NONE,
                30000,
                None,
                on_done,
                None,
            )
        except GLib.Error as error:
            logger.warning(f"Bluetooth: {method} failed: {error.message}")
            self.emit("operation-failed", format_error_message(error.message))
