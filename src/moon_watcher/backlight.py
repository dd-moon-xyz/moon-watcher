import logging

import pigpio

from .config import Settings

logger = logging.getLogger(__name__)


class Backlight:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.gpio = None
        self.previous = None

    def connect(self) -> None:
        if self.gpio is not None:
            return

        try:
            self.gpio = pigpio.pi()
            if not self.gpio.connected:
                raise ConnectionError("pigpiod unavailable")

            pin = self.settings.pin
            try:
                self.previous = self.gpio.get_PWM_dutycycle(pin)
            except pigpio.error:
                self.previous = self.gpio.read(pin) * 255

            self.gpio.set_PWM_dutycycle(pin, self.settings.brightness)
        except (OSError, pigpio.error) as error:
            logger.warning("Backlight unavailable: %s", error)
            self.close()

    def close(self) -> None:
        if self.gpio is None:
            return

        try:
            if self.previous is not None:
                self.gpio.set_PWM_dutycycle(self.settings.pin, self.previous)
        except (OSError, pigpio.error) as error:
            logger.warning("Cannot restore backlight: %s", error)
        finally:
            self.gpio.stop()
            self.gpio = None
            self.previous = None
