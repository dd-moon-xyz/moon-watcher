import asyncio
import logging
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from time import monotonic
from typing import Literal

import httpx
from PIL import Image
from pydantic import BaseModel, HttpUrl

from .config import Settings
from .images import decode

logger = logging.getLogger(__name__)


FETCH_ERRORS = (
    KeyError,
    httpx.HTTPError,
    httpx.InvalidURL,
    ValueError,
    OSError,
    Image.DecompressionBombError,
)


class FrameSet(BaseModel):
    frameSetPath: str
    itemFilename: Literal["moon.%04d.jpg"]


class Images(BaseModel):
    south: FrameSet


class Year(BaseModel):
    images: Images


class Manifest(BaseModel):
    frameBaseUrl: HttpUrl
    years: dict[int, Year]

    def url(self, hour: datetime) -> str:
        frame = (hour.timetuple().tm_yday - 1) * 24 + hour.hour + 1
        image = self.years[hour.year].images.south
        filename = image.itemFilename % frame
        return (
            f"{self.frameBaseUrl}{image.frameSetPath}"
            f"/_jcr_content/items/{filename}"
        )


def frame_hour(now: datetime) -> datetime:
    return (now + timedelta(minutes=30)).replace(
        minute=0, second=0, microsecond=0
    )


def retry_after(response: httpx.Response) -> float:
    value = response.headers.get("Retry-After", "")
    if value.isdecimal():
        return float(value)

    try:
        return (
            parsedate_to_datetime(value) - datetime.now(UTC)
        ).total_seconds()
    except TypeError, ValueError, OverflowError:
        return 0


class MoonProvider:
    def __init__(self, client: httpx.AsyncClient, settings: Settings):
        self.client = client
        self.settings = settings
        self.manifest: Manifest | None = None
        self.expires = 0.0
        self.lock = asyncio.Lock()

    async def download(self, url: str, limit: int, types: set[str]) -> bytes:
        async with self.client.stream("GET", url) as response:
            response.raise_for_status()
            mime = response.headers.get("content-type", "").partition(";")[0]
            if mime.lower() not in types:
                raise ValueError(f"Unexpected content type {mime}")

            data = bytearray()
            async for chunk in response.aiter_bytes(65536):
                if len(data) + len(chunk) > limit:
                    raise ValueError(f"Response exceeds {limit} bytes")

                data.extend(chunk)

            return bytes(data)

    async def image_url(self, hour: datetime) -> str:
        if self.manifest is None or monotonic() >= self.expires:
            data = await self.download(
                self.settings.manifest_url,
                self.settings.manifest_limit,
                {"application/json", "text/html"},
            )

            self.manifest = Manifest.model_validate_json(data)
            self.expires = monotonic() + self.settings.manifest_ttl

        return self.manifest.url(hour)

    async def fetch(self, hour: datetime) -> bytes:
        refreshed = False
        for attempt in range(self.settings.attempts):
            delay = 2**attempt
            try:
                async with self.lock:
                    url = await self.image_url(hour)

                data = await self.download(
                    url, self.settings.image_limit, {"image/jpeg", "image/png"}
                )

                await asyncio.to_thread(decode, data, self.settings)
                return data
            except FETCH_ERRORS as error:
                if attempt + 1 == self.settings.attempts:
                    raise

                missing = isinstance(error, KeyError)
                if isinstance(error, httpx.HTTPStatusError):
                    status = error.response.status_code
                    if status not in {404, 408, 429, 500, 502, 503, 504}:
                        raise

                    missing = status == 404
                    delay = max(delay, retry_after(error.response))

                if missing:
                    if refreshed or self.manifest is None:
                        raise

                    self.manifest = None
                    refreshed = True

                logger.warning(
                    "Retrying frame %s in %ss: %s", hour, delay, error
                )

                await asyncio.sleep(delay)
