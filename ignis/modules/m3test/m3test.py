from i18n import tr
from ignis import widgets, utils
from modules.m3components import Button, Slider
from ignis.services.notifications import Notification, NotificationService
from gi.repository import GLib

notifications = NotificationService.get_default()


class Popup(widgets.Revealer):
    def __init__(self, notification: Notification, **kwargs):
        widget = ExoNotification(notification)
        super().__init__(child=widget, transition_type="slide_down", **kwargs)

        notification.connect("closed", lambda x: self.destroy())

    def destroy(self):
        self.reveal_child = False
        utils.Timeout(self.transition_duration, self.unparent)


class NotificationList(widgets.Box):
    __gtype_name__ = "NotificationList"

    def __init__(self):
        loading_notifications_label = widgets.Label(
            label=tr('text.loading_notifications'),
            valign="center",
            vexpand=True,
            css_classes=["notification-center-info-label"],
        )

        super().__init__(
            vertical=True,
            child=[loading_notifications_label],
            vexpand=True,
            css_classes=["rec-unset"],
            spacing=2,
            setup=lambda self: notifications.connect(
                "notified",
                lambda x, notification: self.__on_notified(notification),
            ),
        )

        utils.ThreadTask(
            self.__load_notifications,
            lambda result: self.set_child(result),
        ).run()

    def __on_notified(self, notification: Notification) -> None:
        notify = Popup(notification)
        self.prepend(notify)
        notify.reveal_child = True

    def __load_notifications(self) -> list[widgets.Label | Popup]:
        contents: list[widgets.Label | Popup] = []
        for i in notifications.notifications:
            GLib.idle_add(lambda i=i: contents.append(Popup(i, reveal_child=True)))

        contents.append(
            widgets.Label(
                label=tr('text.no_notifications'),
                valign="center",
                vexpand=True,
                visible=notifications.bind(
                    "notifications", lambda value: len(value) == 0
                ),
                css_classes=["notification-center-info-label"],
            )
        )
        return contents


class M3Test(widgets.RegularWindow):
    def __init__(self) -> None:
        super().__init__(
            css_classes=["m3-testing-window"],
            hide_on_close=True,
            visible=False,
            title=tr('text.material_3_testing_window'),
            namespace="M3Test",
            child=widgets.Scroll(
                child=widgets.Box(
                    style="padding: 20px;",
                    vertical=True,
                    spacing=10,
                    halign="center",
                    child=[
                        # Label Only
                        widgets.Label(
                            label=tr('text.label_only'), css_classes=["settings-category-label"]
                        ),
                        Button.button(label=tr('text.elevated'), type="elevated"),
                        Button.button(label=tr('text.filled'), type="filled"),
                        Button.button(label=tr('text.tonal'), type="tonal"),
                        Button.button(label=tr('text.outlined'), type="outlined"),
                        Button.button(label=tr('text.text'), type="text"),
                        # Icon + Label
                        widgets.Label(
                            label=tr('text.icon_label'),
                            css_classes=["settings-category-label"],
                        ),
                        Button.button(icon="edit", label=tr('text.elevated'), type="elevated"),
                        Button.button(icon="edit", label=tr('text.filled'), type="filled"),
                        Button.button(icon="edit", label=tr('text.tonal'), type="tonal"),
                        Button.button(icon="edit", label=tr('text.outlined'), type="outlined"),
                        Button.button(icon="edit", label=tr('text.text'), type="text"),
                        # Icon Only
                        widgets.Label(
                            label=tr('text.icon_only'), css_classes=["settings-category-label"]
                        ),
                        Button.button(icon="edit", type="elevated"),
                        Button.button(icon="edit", type="filled"),
                        Button.button(icon="edit", type="tonal"),
                        Button.button(icon="edit", type="outlined"),
                        Button.button(icon="edit", type="text"),
                        # Extra Small
                        widgets.Label(
                            label=tr('text.extra_small'), css_classes=["settings-category-label"]
                        ),
                        Button.button(
                            icon="edit", label=tr('text.elevated'), type="elevated", size="xs"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.filled'), type="filled", size="xs"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.tonal'), type="tonal", size="xs"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.outlined'), type="outlined", size="xs"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.text'), type="text", size="xs"
                        ),
                        # Small
                        widgets.Label(
                            label=tr('text.small'), css_classes=["settings-category-label"]
                        ),
                        Button.button(icon="edit", label=tr('text.elevated'), type="elevated"),
                        Button.button(icon="edit", label=tr('text.filled'), type="filled"),
                        Button.button(icon="edit", label=tr('text.tonal'), type="tonal"),
                        Button.button(icon="edit", label=tr('text.outlined'), type="outlined"),
                        Button.button(icon="edit", label=tr('text.text'), type="text"),
                        # Medium
                        widgets.Label(
                            label=tr('text.medium'), css_classes=["settings-category-label"]
                        ),
                        Button.button(
                            icon="edit", label=tr('text.elevated'), type="elevated", size="m"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.filled'), type="filled", size="m"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.tonal'), type="tonal", size="m"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.outlined'), type="outlined", size="m"
                        ),
                        Button.button(icon="edit", label=tr('text.text'), type="text", size="m"),
                        # Large
                        widgets.Label(
                            label=tr('text.large'), css_classes=["settings-category-label"]
                        ),
                        Button.button(
                            icon="edit", label=tr('text.elevated'), type="elevated", size="l"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.filled'), type="filled", size="l"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.tonal'), type="tonal", size="l"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.outlined'), type="outlined", size="l"
                        ),
                        Button.button(icon="edit", label=tr('text.text'), type="text", size="l"),
                        # Extra Large
                        widgets.Label(
                            label=tr('text.extra_large'), css_classes=["settings-category-label"]
                        ),
                        Button.button(
                            icon="edit", label=tr('text.elevated'), type="elevated", size="xl"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.filled'), type="filled", size="xl"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.tonal'), type="tonal", size="xl"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.outlined'), type="outlined", size="xl"
                        ),
                        Button.button(
                            icon="edit", label=tr('text.text'), type="text", size="xl"
                        ),
                        # Connected Button Groups
                        widgets.Label(
                            label=tr('text.connected_button_groups'),
                            css_classes=["settings-category-label"],
                        ),
                        Button.connected_group(
                            child=[
                                Button.button(
                                    icon="counter_1", label=tr('text.first'), shape="square"
                                ),
                                Button.button(
                                    icon="counter_2", label=tr('text.second'), shape="square"
                                ),
                                Button.button(
                                    icon="counter_3", label=tr('text.third'), shape="square"
                                ),
                                Button.button(
                                    icon="counter_4", label=tr('text.fourth'), shape="square"
                                ),
                                Button.button(
                                    icon="counter_5", label=tr('text.fifth'), shape="square"
                                ),
                                Button.button(
                                    icon="counter_6", label=tr('text.sixth'), shape="square"
                                ),
                            ]
                        ),
                        # Switches
                        widgets.Label(
                            label=tr('text.switches'), css_classes=["settings-category-label"]
                        ),
                        widgets.Switch(halign="center"),
                        widgets.Switch(active=True, halign="center"),
                        # Checkboxes
                        widgets.Label(
                            label=tr('text.checkboxes'), css_classes=["settings-category-label"]
                        ),
                        widgets.CheckButton(label=tr('text.checkbox_1'), halign="center"),
                        widgets.CheckButton(
                            label=tr('text.checkbox_2'), active=True, halign="center"
                        ),
                        # Radio Buttons
                        widgets.Label(
                            label=tr('text.radio_buttons'),
                            css_classes=["settings-category-label"],
                        ),
                        widgets.CheckButton(
                            group=widgets.CheckButton(label=tr('text.radio_button_2')),
                            label=tr('text.radio_button_1'),
                            halign="center",
                        ),
                        widgets.CheckButton(
                            group=widgets.CheckButton(label=tr('text.radio_button_3')),
                            label=tr('text.radio_button_2'),
                            halign="center",
                        ),
                        widgets.CheckButton(
                            group=widgets.CheckButton(label=tr('text.radio_button_4')),
                            label=tr('text.radio_button_3'),
                            halign="center",
                        ),
                        widgets.CheckButton(
                            group=widgets.CheckButton(label="radiobutton"),
                            label=tr('text.radio_button_4'),
                            halign="center",
                        ),
                        # Sliders
                        widgets.Label(
                            label=tr('text.sliders'), css_classes=["settings-category-label"]
                        ),
                        Slider.slider(0, 100, 10, icon="volume_up"),
                        Slider.slider(0, 100, 10, icon="volume_up", sensitive=False),
                        # Notifications
                        # widgets.Box(
                        #     vertical=True,
                        #     vexpand=True,
                        #     css_classes=["notification-center"],
                        #     child=[
                        #         widgets.Box(
                        #             css_classes=["notification-center-header", "rec-unset"],
                        #             child=[
                        #                 widgets.Label(
                        #                     label=notifications.bind(
                        #                         "notifications", lambda value: str(len(value))
                        #                     ),
                        #                     css_classes=["notification-count"],
                        #                 ),
                        #                 widgets.Label(
                        #                     label="notifications",
                        #                     css_classes=["notification-header-label"],
                        #                 ),
                        #                 widgets.Button(
                        #                     child=widgets.Label(label="Clear all"),
                        #                     halign="end",
                        #                     hexpand=True,
                        #                     on_click=lambda x: notifications.clear_all(),
                        #                     css_classes=["notification-clear-all"],
                        #                 ),
                        #             ],
                        #         ),
                        #         widgets.Scroll(
                        #             height_request=600,
                        #             child=NotificationList(),
                        #             vexpand=True,
                        #         ),
                        #     ],
                        # )
                    ],
                )
            ),
        )
