import asyncio
import os
import re

from ignis.services.backlight import BacklightService
from loguru import logger

DDC_DEBOUNCE_SECONDS = 0.12
DDC_TIMEOUT_SECONDS = 5.0


class Brightness:
    def __init__(self):
        self._backlight = BacklightService.get_default()
        self._listeners = []

        self._ddc_started = False
        self._ddc_available = False
        self._ddc_percent = None
        self._ddc_max = 100
        self._ddc_target_percent = None
        self._ddc_last_value = None
        self._ddc_generation = 0
        self._ddc_write_task = None

        self._backlight.connect("notify::brightness", self._notify)
        self._backlight.connect("notify::available", self._notify)

    @property
    def available(self):
        if self._backlight.available:
            return True
        return self._ddc_available

    @property
    def percent(self):
        if self._backlight.available:
            max_brightness = self._backlight.max_brightness
            if max_brightness > 0:
                return round(self._backlight.brightness / max_brightness * 100)
        if self._ddc_percent is not None:
            return self._ddc_percent
        return 0

    def connect(self, callback):
        self._listeners.append(callback)
        return callback

    def _notify(self, *args):
        for callback in list(self._listeners):
            callback()

    def start(self):
        if self._ddc_started or self._backlight.available:
            return
        self._ddc_started = True
        asyncio.create_task(self._detect_ddc())

    async def _run(self, *args):
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        try:
            proc = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
        except OSError as error:
            return 1, "", str(error)
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=DDC_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return 1, "", "timeout"
        return (
            proc.returncode,
            stdout.decode(errors="replace"),
            stderr.decode(errors="replace"),
        )

    async def _detect_ddc(self):
        rc, stdout, stderr = await self._run("ddcutil", "detect", "--brief")
        if rc != 0 or "Display" not in stdout:
            logger.debug(
                "ddcutil detect unavailable: rc={} out={!r} err={!r}",
                rc,
                stdout,
                stderr,
            )
            return

        rc, stdout, stderr = await self._run("ddcutil", "getvcp", "10", "--brief")
        if rc != 0:
            logger.debug(
                "ddcutil getvcp failed: rc={} out={!r} err={!r}",
                rc,
                stdout,
                stderr,
            )
            return

        match = re.search(r"VCP\s+10\s+\w+\s+(\d+)\s+(\d+)", stdout)
        if not match:
            logger.debug("ddcutil getvcp unparsed: {!r}", stdout)
            return

        current = int(match.group(1))
        maximum = int(match.group(2))
        if maximum <= 0:
            return

        self._ddc_max = maximum
        self._ddc_percent = max(1, min(100, round(current / maximum * 100)))
        self._ddc_target_percent = self._ddc_percent
        self._ddc_last_value = current
        self._ddc_available = True
        self._notify()

    def set_percent(self, percent):
        percent = max(1, min(100, int(round(percent))))
        if self._backlight.available:
            max_brightness = self._backlight.max_brightness
            if max_brightness <= 0:
                return
            self._backlight.brightness = max(
                1, int(percent / 100 * max_brightness)
            )
            return
        if not self._ddc_available:
            return
        if (
            self._ddc_target_percent == percent
            and self._ddc_write_task
            and not self._ddc_write_task.done()
        ):
            return

        self._ddc_percent = percent
        self._ddc_target_percent = percent
        self._ddc_generation += 1
        self._notify()
        if self._ddc_write_task is None or self._ddc_write_task.done():
            self._ddc_write_task = asyncio.create_task(self._ddc_write_loop())

    def adjust_percent(self, delta):
        if not self.available:
            return
        self.set_percent(self.percent + delta)

    async def _ddc_write_loop(self):
        while True:
            generation = self._ddc_generation
            await asyncio.sleep(DDC_DEBOUNCE_SECONDS)
            if generation != self._ddc_generation:
                continue

            percent = self._ddc_target_percent
            if percent is None:
                return
            value = max(1, min(self._ddc_max, round(percent / 100 * self._ddc_max)))
            if value == self._ddc_last_value:
                return

            rc, stdout, stderr = await self._run(
                "ddcutil", "setvcp", "10", str(value)
            )
            if rc == 0:
                self._ddc_last_value = value
            else:
                logger.warning(
                    "ddcutil setvcp {} failed: rc={} out={!r} err={!r}",
                    value,
                    rc,
                    stdout,
                    stderr,
                )
            if generation == self._ddc_generation:
                return


brightness = Brightness()
