import asyncio
import logging
import signal
from datetime import UTC, datetime, timedelta

import httpx
import pygame

from .backlight import Backlight
from .config import Settings
from .display import Display
from .images import prepare
from .nasa import MoonProvider, frame_hour
from .pool import FramePool

logger = logging.getLogger(__name__)


async def maintain(pool: FramePool) -> None:
    while True:
        hour = frame_hour(datetime.now(UTC))
        try:
            delay = await pool.fill(hour)
        except OSError as error:
            logger.warning("Cannot maintain frame pool: %s", error)
            delay = pool.settings.retry_seconds

        boundary = hour + timedelta(minutes=30)
        remaining = max(0, (boundary - datetime.now(UTC)).total_seconds())
        await asyncio.sleep(remaining if delay is None else delay)


async def refresh(
    pool: FramePool, display: Display, backlight: Backlight
) -> None:
    shown = None
    while True:
        pool.ready.clear()
        hour = frame_hour(datetime.now(UTC))
        backlight.connect()
        if shown != hour:
            pixels = await asyncio.to_thread(pool.read, hour)
            if pixels is not None:
                display.show(pixels)
                shown = hour
                logger.info("Showing cached frame %s", hour)

            if shown is None and display.surface is None:
                settings = pool.settings
                display.show(
                    prepare(settings.connecting.read_bytes(), settings)
                )

        boundary = hour + timedelta(minutes=30)
        remaining = (boundary - datetime.now(UTC)).total_seconds()
        try:
            await asyncio.wait_for(pool.ready.wait(), timeout=remaining)
        except TimeoutError:
            pass


async def run(settings: Settings) -> None:
    backlight = Backlight(settings)
    pygame.display.init()
    try:
        display = Display(settings)
        async with httpx.AsyncClient() as client, asyncio.TaskGroup() as tasks:
            provider = MoonProvider(client, settings)
            pool = FramePool(provider)
            worker = tasks.create_task(refresh(pool, display, backlight))
            downloads = tasks.create_task(maintain(pool))
            while not display.quitting():
                await asyncio.sleep(settings.poll_seconds)

            worker.cancel()
            downloads.cancel()
    finally:
        pygame.display.quit()
        backlight.close()


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )

    logging.getLogger("httpx").setLevel(logging.WARNING)
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    assert task is not None
    loop.add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        await run(Settings())
    except asyncio.CancelledError:
        pass
    finally:
        loop.remove_signal_handler(signal.SIGTERM)


if __name__ == "__main__":
    asyncio.run(main())
