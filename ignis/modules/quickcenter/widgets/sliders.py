import asyncio
from ignis import widgets
from ignis.services.audio import AudioService
from ignis.window_manager import WindowManager
from modules.shared_modules.brightness import brightness

audio = AudioService.get_default()
window_manager = WindowManager.get_default()


class QuickSliders(widgets.Box):
    def __init__(self):
        brightness.start()
        self._syncing_brightness = False
        children = []
        if audio.speaker:
            self.volume_slider = widgets.Scale(
                min=0,
                max=100,
                step=1.0,
                on_change=self.on_volume_changed,
                hexpand=True,
            )
            volume_box = widgets.Box(
                css_classes=["m3-slider"],
                child=[
                    widgets.Label(label="volume_up", css_classes=["m3-icon"]),
                    self.volume_slider,
                ],
                spacing=12,
            )
            children.append(volume_box)

        self.brightness_slider = widgets.Scale(
            min=1,
            max=100,
            step=1.0,
            value=brightness.percent if brightness.available else 100,
            on_change=self.on_brightness_changed,
            hexpand=True,
        )
        self.brightness_box = widgets.Box(
            css_classes=["m3-slider"],
            child=[
                widgets.Label(label="brightness_6", css_classes=["m3-icon"]),
                self.brightness_slider,
            ],
            spacing=12,
            visible=brightness.available,
        )
        children.append(self.brightness_box)

        super().__init__(
            css_classes=["quick-sliders-container"],
            hexpand=True,
            halign="fill",
            spacing=2,
            vertical=True,
            child=children,
        )

        if audio.speaker:
            audio.speaker.connect("notify::volume", self._on_volume_changed)
            audio.speaker.connect("notify::is-muted", self._on_volume_changed)
        brightness.connect(self._on_brightness_changed)

    def _on_volume_changed(self, stream, *_):
        if stream.is_muted:
            self.volume_slider.set_value(0)
        else:
            self.volume_slider.set_value(stream.volume)

    def _on_brightness_changed(self):
        self.brightness_box.set_visible(brightness.available)
        if not brightness.available:
            return
        self._syncing_brightness = True
        try:
            self.brightness_slider.set_value(brightness.percent)
        finally:
            self._syncing_brightness = False

    def on_volume_changed(self, slider):
        value = slider.get_value()
        self.set_suppress_osd_flag()
        audio.speaker.volume = value

    def on_brightness_changed(self, slider):
        if self._syncing_brightness:
            return
        brightness.set_percent(slider.get_value())

    def set_suppress_osd_flag(self):
        window_manager.suppress_osd = True
        asyncio.create_task(self.reset_suppress_osd_flag())

    async def reset_suppress_osd_flag(self):
        await asyncio.sleep(0.1)
        window_manager.suppress_osd = False
