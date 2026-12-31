from i18n import tr
from ignis import widgets, utils
from ignis.services.notifications import Notification, NotificationService
from ignis.window_manager import WindowManager
from gi.repository import GLib, Gtk
from ...notifications import ExoNotification

notifications = NotificationService.get_default()
window_manager = WindowManager.get_default()

class Popup(widgets.Revealer):
    def __init__(self, notification: Notification, **kwargs):
        widget = ExoNotification(notification)
        super().__init__(child=widget, transition_type="slide_down", **kwargs)

        notification.connect("closed", lambda x: self.destroy())

    def destroy(self):
        self.reveal_child = False
        utils.Timeout(self.transition_duration, self.unparent)


HISTORY_BATCH_SIZE = 20


class Notifications(widgets.Box):
    def __init__(self):
        self._pending = list(reversed(notifications.notifications))
        self._loaded_popups = []
        self._initial_loaded = False

        loading_notifications_label = widgets.Label(
            label=tr('text.loading_notifications'),
            valign="center",
            vexpand=True,
            css_classes=["notification-center-info-label"],
        )
        self._empty_labels = [
            widgets.Label(
                label="notifications_off",
                valign="end",
                vexpand=True,
                css_classes=["notification-center-info-icon"],
                visible=notifications.bind(
                    "notifications", lambda value: len(value) == 0
                ),
            ),
            widgets.Label(
                label=tr('text.no_notifications'),
                valign="start",
                vexpand=True,
                css_classes=["notification-center-info-label"],
                visible=notifications.bind(
                    "notifications", lambda value: len(value) == 0
                ),
            ),
        ]

        super().__init__(
            vertical=True,
            child=[loading_notifications_label],
            vexpand=True,
            css_classes=["notification-center-content"],
            spacing=2,
            setup=lambda self: notifications.connect(
                "notified",
                lambda x, notification: self.__on_notified(notification),
            ),
        )

        GLib.idle_add(self.__load_next_batch)

    def __on_notified(self, notification: Notification) -> None:
        notify = Popup(notification)
        self.prepend(notify)
        notify.reveal_child = True

    def has_more(self) -> bool:
        return bool(self._pending)

    def load_more(self) -> bool:
        if not self._pending:
            return False
        self.__load_next_batch()
        return True

    def __load_next_batch(self) -> bool:
        if not self._pending:
            if not self._initial_loaded:
                self._initial_loaded = True
                self.set_child(self._empty_labels)
            return False

        batch = self._pending[:HISTORY_BATCH_SIZE]
        del self._pending[:HISTORY_BATCH_SIZE]
        current_ids = {item.id for item in notifications.notifications}
        popups = [
            Popup(item, reveal_child=True)
            for item in batch
            if item.id in current_ids
        ]
        self._loaded_popups.extend(popups)

        if not self._initial_loaded:
            self._initial_loaded = True
            self.set_child(self._loaded_popups + self._empty_labels)
        else:
            for label in self._empty_labels:
                self.remove(label)
            for popup in popups:
                self.append(popup)
            for label in self._empty_labels:
                self.append(label)
        return False


class NotificationCenter(widgets.Box):
    __gtype_name__ = "NotificationCenter"

    def __init__(self):
        history = Notifications()
        scroll = widgets.Scroll(child=history, vexpand=True)
        scroll.set_overflow(Gtk.Overflow.HIDDEN)
        adjustment = scroll.get_vadjustment()

        def load_more_if_needed(adjustment):
            if not history.has_more():
                return
            if adjustment.get_value() <= 0:
                return
            if adjustment.get_upper() <= 0 or adjustment.get_page_size() <= 0:
                return
            remaining = adjustment.get_upper() - (
                adjustment.get_value() + adjustment.get_page_size()
            )
            if remaining <= adjustment.get_page_size():
                history.load_more()

        adjustment.connect("value-changed", load_more_if_needed)

        super().__init__(
            vertical=True,
            vexpand=True,
            css_classes=["notification-center"],
            spacing=10,
            child=[
                scroll,
            ],
        )
