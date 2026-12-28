from i18n import tr
from ignis import widgets
from modules.m3components.button import Button
from user_settings import user_settings
from ..widgets import (
    CategoryLabel,
    SettingsRow,
    SwitchRow,
    make_toggle_buttons,
    make_independent_toggle_buttons,
)
from scripts import BarStyles, send_notification
from ignis.options import options


class NotificationsCategory(widgets.Box):
    def __init__(self):
        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[
                CategoryLabel(tr('text.notifications'), "notifications"),
                SwitchRow(
                    title=tr('text.do_not_disturb'),
                    description=tr('text.when_enabled_will_stop_popups_for_new_notifications'),
                    active=options.notifications.dnd,
                    on_change=lambda x, active: options.notifications.set_dnd(active),
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.popup_timeout'),
                    description=tr('text.how_long_in_seconds_should_a_notification_popup_stay_on_screen'),
                    child=[
                        widgets.SpinButton(
                            min=1,
                            max=60,
                            step=1,
                            value=(options.notifications.popup_timeout / 1000),
                            on_change=lambda _,
                            value: options.notifications.set_popup_timeout(
                                value * 1000
                            ),
                        )
                    ],
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.max_popups'),
                    description=tr('text.how_many_popup_notifications_can_be_shown_at_once'),
                    child=[
                        widgets.SpinButton(
                            min=1,
                            max=20,
                            step=1,
                            value=options.notifications.max_popups_count,
                            on_change=lambda _,
                            value: options.notifications.set_max_popups_count(value),
                        )
                    ],
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.popup_location'),
                    description=tr('text.pick_a_location_for_your_notification_popups'),
                    child=[
                        make_toggle_buttons(
                            [
                                ("", ["top", "left"], "north_west"),
                                (tr('text.top'), ["top"], "north"),
                                ("", ["top", "right"], "north_east"),
                                ("", ["bottom", "left"], "south_west"),
                                (tr('text.bottom'), ["bottom"], "south"),
                                ("", ["bottom", "right"], "south_east"),
                            ],
                            lambda: user_settings.interface.notifications.anchor,
                            user_settings.interface.notifications.set_anchor,
                            on_any_click=None,
                        ),
                    ],
                ),
                widgets.Separator(),
                SwitchRow(
                    title=tr('text.compact_pop_up'),
                    description=tr('text.show_a_more_compact_pop_up_for_incoming_notifications'),
                    active=user_settings.interface.notifications.compact_popup,
                    on_change=lambda x,
                    active: user_settings.interface.notifications.set_compact_popup(
                        active
                    ),
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.send_a_test_notification'),
                    child=[
                        Button.button(
                            icon="notifications_unread",
                            label=tr('text.test_notification'),
                            halign="start",
                            size="xs",
                            on_click=lambda x: send_notification(
                                tr('text.test_notification'), tr('text.this_is_a_test_notification')
                            ),
                        )
                    ],
                ),
            ],
        )


class RecordingCategory(widgets.Box):
    def __init__(self):
        self.recorder = user_settings.services.recorder

        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[
                CategoryLabel(tr('text.recording'), "screen_record"),
                SettingsRow(
                    title=tr('text.notifications'),
                    description=tr('text.when_should_the_recorder_send_a_notification'),
                    child=[
                        make_independent_toggle_buttons(
                            [
                                (
                                    tr('text.started'),
                                    self.recorder.get_start_notification,
                                    self.recorder.set_start_notification,
                                    "play_arrow",
                                ),
                                (
                                    tr('text.stopped'),
                                    self.recorder.get_stop_notification,
                                    self.recorder.set_stop_notification,
                                    "stop",
                                ),
                            ]
                        )
                    ],
                ),
                widgets.Separator(),
                SwitchRow(
                    title=tr('text.record_audio'),
                    description=tr('text.record_the_systems_audio_when_recording'),
                    active=self.recorder.record_audio,
                    on_change=lambda x, active: self.recorder.set_record_audio(active),
                ),
                widgets.Separator(),
                SettingsRow(
                    title=tr('text.recording_indicator'),
                    description=tr('text.when_to_show_the_recording_indicator_in_the_bar'),
                    child=[
                        make_toggle_buttons(
                            [
                                (tr('text.always'), "always", "visibility"),
                                (tr('text.when_recording'), "recording", "screen_record"),
                            ],
                            lambda: user_settings.interface.modules.options.recording_indicator,
                            BarStyles.setRecordingIndicator,
                            on_any_click=None,
                        ),
                    ],
                ),
            ],
        )


class OSDCategory(widgets.Box):
    def __init__(self):
        self.recorder = user_settings.services.recorder

        super().__init__(
            css_classes=["settings-category"],
            vertical=True,
            spacing=0,
            child=[
                CategoryLabel(tr('text.osd'), "toast"),
                SettingsRow(
                    title=tr('text.popup_location'),
                    description=tr('text.pick_a_location_for_your_osd_popups'),
                    child=[
                        make_toggle_buttons(
                            [
                                ("", ["top", "left"], "north_west"),
                                (tr('text.top'), ["top"], "north"),
                                ("", ["top", "right"], "north_east"),
                                ("", ["left"], "west"),
                                ("", ["right"], "east"),
                                ("", ["bottom", "left"], "south_west"),
                                (tr('text.bottom'), ["bottom"], "south"),
                                ("", ["bottom", "right"], "south_east"),
                            ],
                            lambda: user_settings.services.osd.anchor,
                            user_settings.services.osd.set_anchor,
                            on_any_click=None,
                        ),
                    ],
                ),
                widgets.Separator(),
                SwitchRow(
                    title=tr('text.vertical'),
                    description=tr('text.use_a_vertical_osd_only_takes_effect_when_located_in_corners'),
                    active=user_settings.services.osd.vertical,
                    on_change=lambda x, active: user_settings.services.osd.set_vertical(
                        active
                    ),
                ),
            ],
        )


class ServicesTab(widgets.Box):
    def __init__(self):
        super().__init__(
            vertical=True,
            spacing=8,
            css_classes=["settings-body"],
            hexpand=False,
            halign="center",
            width_request=800,
        )
        self.append(NotificationsCategory())
        self.append(RecordingCategory())
        self.append(OSDCategory())
