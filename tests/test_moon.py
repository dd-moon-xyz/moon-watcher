import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

import httpx
import pygame

from moon_watcher.__main__ import refresh, run
from moon_watcher.backlight import Backlight
from moon_watcher.config import Settings
from moon_watcher.display import Display
from moon_watcher.images import persist, prepare
from moon_watcher.nasa import Manifest, MoonProvider, frame_hour
from moon_watcher.pool import FramePool

HOUR = datetime(2024, 3, 1, tzinfo=UTC)
IMAGE = Settings().connecting.read_bytes()


def manifest(year=2024, path="frames"):
    south = {"frameSetPath": path, "itemFilename": "moon.%04d.jpg"}
    return {
        "frameBaseUrl": "https://example.org/",
        "years": {str(year): {"images": {"south": south}}},
    }


class Frames(TestCase):
    def test_rounding(self):
        self.assertEqual(frame_hour(HOUR.replace(minute=29)), HOUR)
        self.assertEqual(
            frame_hour(HOUR.replace(minute=30)), HOUR.replace(hour=1)
        )

        end = datetime(2024, 12, 31, 23, 30, tzinfo=UTC)
        self.assertEqual(frame_hour(end), datetime(2025, 1, 1, tzinfo=UTC))

    def test_leap_year(self):
        url = Manifest.model_validate(manifest()).url(HOUR)
        self.assertTrue(url.endswith("moon.1441.jpg"))

    def test_cache_and_corruption(self):
        with TemporaryDirectory() as directory:
            settings = Settings(cache=Path(directory) / "last", size=(20, 30))
            pool = FramePool(Mock(settings=settings))
            path = pool.path(HOUR)
            persist(IMAGE, path)
            self.assertEqual(len(pool.read(HOUR)), 20 * 30 * 3)
            path.write_bytes(b"broken")
            self.assertIsNone(pool.read(HOUR))
            self.assertIn(HOUR, pool.missing(HOUR))

    def test_dimensions(self):
        for settings in (Settings(max_dimension=100), Settings(crop=400)):
            with self.assertRaises(ValueError):
                prepare(IMAGE, settings)

    @patch("moon_watcher.backlight.pigpio.pi")
    def test_backlight(self, pi):
        gpio = pi.return_value
        gpio.connected = False
        light = Backlight(Settings())
        light.connect()
        gpio.stop.assert_called_once()
        gpio.connected = True
        gpio.get_PWM_dutycycle.return_value = 75
        light.connect()
        gpio.set_PWM_dutycycle.assert_called_once_with(19, 255)
        light.close()
        gpio.set_PWM_dutycycle.assert_called_with(19, 75)


class Network(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.handler = Mock()
        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
        )

        self.provider = MoonProvider(self.client, Settings(size=(20, 20)))
        self.valid = httpx.Response(
            200,
            json=manifest(),
            headers={"Content-Type": "text/html; charset=utf-8"},
        )

        self.image = httpx.Response(
            200, content=IMAGE, headers={"Content-Type": "image/png"}
        )

        self.sleep = self.enterContext(patch("moon_watcher.nasa.asyncio.sleep"))

    async def test_download(self):
        self.handler.side_effect = [self.valid, self.image]
        self.assertEqual(await self.provider.fetch(HOUR), IMAGE)
        self.assertEqual(self.handler.call_count, 2)

    async def test_missing_year(self):
        self.handler.side_effect = [
            httpx.Response(200, json=manifest(2023)),
            self.valid,
            self.image,
        ]
        await self.provider.fetch(HOUR)
        self.assertEqual(self.handler.call_count, 3)

    async def test_missing_path(self):
        updated = httpx.Response(200, json=manifest(path="updated"))
        self.handler.side_effect = [
            self.valid,
            httpx.Response(404),
            updated,
            self.image,
        ]
        await self.provider.fetch(HOUR)
        self.assertIn("/updated/", str(self.handler.call_args.args[0].url))

    async def test_invalid_manifest(self):
        self.handler.side_effect = lambda request: httpx.Response(
            200, json={"years": None}
        )

        with self.assertRaises(ValueError):
            await self.provider.fetch(HOUR)

        self.assertEqual(self.handler.call_count, 5)

    async def test_forbidden(self):
        self.handler.return_value = httpx.Response(403)
        with self.assertRaises(httpx.HTTPStatusError):
            await self.provider.fetch(HOUR)

        self.sleep.assert_not_awaited()

    async def test_retry(self):
        self.handler.side_effect = [
            httpx.ConnectTimeout("offline"),
            httpx.Response(429, headers={"Retry-After": "30"}),
            self.valid,
            httpx.Response(
                200, content=b"bad", headers={"Content-Type": "image/jpeg"}
            ),
            self.image,
        ]

        await self.provider.fetch(HOUR)
        self.sleep.assert_any_await(30)

    async def test_limit(self):
        self.handler.return_value = self.image
        with self.assertRaises(ValueError):
            await self.provider.download(
                "https://example.org", 8, {"image/png"}
            )


class PoolTests(IsolatedAsyncioTestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.settings = Settings(cache=Path(directory), size=(20, 20))
        self.provider = Mock(settings=self.settings)
        self.pool = FramePool(self.provider)

    @patch("moon_watcher.pool.tqdm")
    async def test_rolling_month(self, bar):
        import io

        from PIL import Image

        buffer = io.BytesIO()
        Image.new("RGB", (16, 16)).save(buffer, format="JPEG")
        active = peak = 0

        async def download(hour):
            nonlocal active, peak
            active += 1
            peak = max(active, peak)
            await asyncio.sleep(0.001)
            active -= 1
            return buffer.getvalue()

        self.provider.fetch = AsyncMock(side_effect=download)
        await self.pool.fill(HOUR)
        self.assertEqual(peak, 3)
        self.assertEqual(bar.call_args.kwargs["total"], 720)
        self.assertTrue(bar.call_args.kwargs["ascii"])
        self.assertEqual(bar.call_args.kwargs["colour"], "#888888")
        self.assertEqual(
            bar.return_value.__enter__.return_value.update.call_count, 720
        )
        self.assertTrue(self.pool.ready.is_set())
        self.assertEqual(self.provider.fetch.await_count, 720)
        self.assertEqual(len(self.pool.read(HOUR)), 1200)
        restart = FramePool(self.provider)
        await restart.fill(HOUR)
        self.assertEqual(self.provider.fetch.await_count, 720)
        await restart.fill(HOUR + timedelta(hours=1))
        self.assertEqual(bar.call_args.kwargs["initial"], 719)
        self.assertEqual(self.provider.fetch.await_count, 721)
        self.assertFalse(self.pool.path(HOUR).exists())
        self.assertTrue(self.pool.path(HOUR + timedelta(days=30)).exists())

    async def test_offline_display(self):
        persist(IMAGE, self.pool.path(HOUR))
        display = Mock()
        display.show.side_effect = asyncio.CancelledError
        with (
            patch("moon_watcher.__main__.frame_hour", return_value=HOUR),
            self.assertRaises(asyncio.CancelledError),
        ):
            await refresh(self.pool, display, Mock())

        display.show.assert_called_once_with(prepare(IMAGE, self.settings))
        self.provider.fetch.assert_not_called()

    @patch("moon_watcher.pool.tqdm")
    async def test_outage(self, bar):
        self.provider.fetch = AsyncMock(
            side_effect=httpx.ConnectTimeout("offline")
        )
        self.assertEqual(
            await self.pool.fill(HOUR), self.settings.retry_seconds
        )
        bar.return_value.__enter__.return_value.update.assert_not_called()
        self.assertFalse(self.pool.ready.is_set())


@patch.dict(os.environ, SDL_VIDEODRIVER="dummy")
class Screen(IsolatedAsyncioTestCase):
    async def test_center(self):
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        display = Display(Settings(size=(2, 2)))
        display.show(bytes([255, 0, 0]) * 4)
        center = display.screen.get_rect().center
        self.assertEqual(display.screen.get_at(center)[:3], (255, 0, 0))

    @patch.object(Backlight, "connect")
    async def test_escape_cancels_fetch(self, connect):
        async def pending(*args):
            pygame.event.post(
                pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
            )

            await asyncio.Event().wait()

        with patch.object(
            MoonProvider, "fetch", new=AsyncMock(side_effect=pending)
        ):
            directory = self.enterContext(TemporaryDirectory())
            settings = Settings(cache=Path(directory), poll_seconds=0.01)
            await asyncio.wait_for(run(settings), timeout=3)

        self.assertFalse(pygame.display.get_init())
