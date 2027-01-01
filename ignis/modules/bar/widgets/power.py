from i18n import tr
from ignis import widgets
from ignis.window_manager import WindowManager

window_manager = WindowManager.get_default()


class PowerWidget:
    def __init__(self):
        self.button = widgets.Button(
            label="power_settings_new",
            css_classes=["m3-icon", "power-button"],
            tooltip_text=tr('text.power'),
            on_click=lambda x: window_manager.toggle_window("PowerMenu"),
            hexpand=True,
            vexpand=True,
            halign="fill",
            valign="fill",
        )

    def widget(self):
        return self.button
