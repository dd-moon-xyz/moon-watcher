import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from .images import decode, persist, prepare
from .nasa import FETCH_ERRORS, MoonProvider, frame_hour, retry_after

logger = logging.getLogger(__name__)


class FramePool:
    def __init__(self, provider: MoonProvider):
        self.provider = provider
        self.settings = provider.settings
        self.ready = asyncio.Event()
        self.verified: dict[Path, int] = {}

    def path(self, hour: datetime) -> Path:
        return self.settings.cache / f"{hour:%Y%m%d%H}.img"

    def load(self, path: Path) -> bytes:
        with path.open("rb") as file:
            data = file.read(self.settings.image_limit + 1)

        if len(data) > self.settings.image_limit:
            raise ValueError("Oversized frame")

        return data

    def read(self, hour: datetime) -> bytes | None:
        path = self.path(hour)
        try:
            return prepare(self.load(path), self.settings)
        except FileNotFoundError:
            return None
        except FETCH_ERRORS as error:
            logger.warning("Cannot read frame %s: %s", path, error)
            return None

    def valid(self, path: Path) -> bool:
        try:
            modified = path.stat().st_mtime_ns
            if self.verified.get(path) != modified:
                decode(self.load(path), self.settings)
                self.verified[path] = modified

            return True
        except FETCH_ERRORS:
            return False

    def missing(self, hour: datetime) -> list[datetime]:
        hours = (
            hour + timedelta(hours=index)
            for index in range(self.settings.cache_days * 24)
        )

        window = {self.path(item): item for item in hours}
        existing = set(self.settings.cache.glob("[0-9]" * 10 + ".img"))
        for expired in existing - window.keys():
            expired.unlink(missing_ok=True)
            self.verified.pop(expired, None)

        return [
            item
            for path, item in window.items()
            if path not in existing or not self.valid(path)
        ]

    async def store(self, hour: datetime) -> None:
        data = await self.provider.fetch(hour)
        await asyncio.to_thread(persist, data, self.path(hour))

    async def fill(self, hour: datetime) -> float | None:
        missing = await asyncio.to_thread(self.missing, hour)
        if not missing:
            return None

        total = self.settings.cache_days * 24
        pending = iter(missing)
        delay = 0
        stopped = False

        async def worker() -> None:
            nonlocal delay, stopped
            for item in pending:
                if stopped:
                    return

                try:
                    await self.store(item)
                    if item == hour or item == frame_hour(datetime.now(UTC)):
                        self.ready.set()

                    progress.update()
                except FETCH_ERRORS as error:
                    logger.warning("Cannot cache %s: %s", item, error)
                    delay = max(delay, self.settings.retry_seconds)
                    if isinstance(error, httpx.HTTPStatusError):
                        delay = max(delay, retry_after(error.response))
                        if (
                            error.response.status_code == 404
                            and self.provider.manifest is not None
                        ):
                            continue

                    stopped = True

        with (
            logging_redirect_tqdm(),
            tqdm(
                total=total,
                initial=total - len(missing),
                desc="Moon cache",
                unit="frame",
                ascii=True,
                colour="#888888",
                dynamic_ncols=True,
            ) as progress,
        ):
            async with asyncio.TaskGroup() as tasks:
                for _ in range(
                    min(len(missing), self.settings.max_concurrency)
                ):
                    tasks.create_task(worker())

        if delay:
            return delay

        logger.info(
            "Frame pool complete for %s days from %s",
            self.settings.cache_days,
            hour,
        )
        return None
