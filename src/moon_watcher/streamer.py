import io
import asyncio
from contextlib import suppress

import pigpio
import pygame

from rich.console import Console
from abc import ABC, abstractmethod
from pydantic import (
    BaseModel,
    PositiveInt,
    NonNegativeFloat,
    NonNegativeInt,
    StrictBool,
    Field,
)

from .schema import DisplayImage


gpio = pigpio.pi()
console = Console()


class Streamer(BaseModel, ABC):
    running: StrictBool = True
    wait_time: NonNegativeFloat = 0.0
    rotation: float = 0.0
    width: PositiveInt = 400
    height: PositiveInt = 400
    brightness: NonNegativeInt = Field(default=255, le=255)

    @abstractmethod
    async def get_display_image(self) -> DisplayImage | None:
        pass

    async def display_images(self, screen: pygame.Surface) -> None:
        while self.running:
            display_image = await self.get_display_image()
            if display_image is None:
                console.log("ERROR: no display_image.", style="red")
                await asyncio.sleep(0.01)
                continue

            surface = pygame.image.load(io.BytesIO(display_image.bytes_image))
            rect = surface.get_rect()
            if self.rotation:
                surface = pygame.transform.rotate(surface, self.rotation)

            screen.blit(surface, surface.get_rect(center=rect.center))
            pygame.display.update()
            await asyncio.sleep(self.wait_time)

    async def run(self) -> None:
        gpio_ready = gpio.connected
        if not gpio_ready:
            console.log("ERROR: gpio not connected.", style="red")

        if gpio_ready:
            gpio.set_PWM_dutycycle(19, self.brightness)

        pygame.display.init()
        try:
            screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            cursor = pygame.Surface((1, 1), pygame.SRCALPHA)
            pygame.mouse.set_cursor((0, 0), cursor)
            pygame.mouse.set_visible(True)
            stream = asyncio.create_task(self.display_images(screen))
            try:
                while self.running and not stream.done():
                    if any(
                        event.type == pygame.QUIT
                        or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE)
                        for event in pygame.event.get()
                    ):
                        self.running = False
                        return

                    await asyncio.sleep(0.01)

                await stream
            finally:
                stream.cancel()
                with suppress(asyncio.CancelledError):
                    await stream

        finally:
            pygame.display.quit()
