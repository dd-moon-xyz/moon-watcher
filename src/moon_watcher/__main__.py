import httpx
import stamina
import asyncio

from pathlib import Path
from functools import lru_cache
from async_lru import alru_cache

from rich.console import Console
from datetime import datetime, timedelta, timezone
from pydantic import StrictStr, PositiveInt

from .streamer import Streamer
from .schema import DisplayImage

from .utils import get_display_image


console = Console()


@lru_cache()
def _get_connecting_image(connecting_image_path: str) -> bytes:
    with open(connecting_image_path, "rb") as file:
        return file.read()


@stamina.retry(on=httpx.HTTPError, attempts=5)
async def _get_req(url: str) -> httpx.Response:
    async with httpx.AsyncClient() as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp


@alru_cache(maxsize=1, ttl=86400)
async def _get_manifest(url: str) -> dict:
    response = await _get_req(url)
    return response.json()


def _get_image_url(manifest: dict, current_time: datetime) -> str:
    nearest_hour = current_time + timedelta(minutes=30)
    frame = (nearest_hour.timetuple().tm_yday - 1) * 24 + nearest_hour.hour + 1
    image = manifest["years"][str(nearest_hour.year)]["images"]["south"]
    filename = image["itemFilename"] % frame
    return (
        f"{manifest['frameBaseUrl']}{image['frameSetPath']}"
        f"/_jcr_content/items/{filename}"
    )


@alru_cache(maxsize=1)
async def _get_display_image(
    url: str,
    width: int,
    height: int,
    crop_size: int,
) -> bytes:
    response = await _get_req(url)
    return get_display_image(
        bytes_image=response.content,
        width=width,
        height=height,
        crop_size=crop_size,
    )


class MoonPhasesStreamer(Streamer):
    manifest_url: StrictStr = (
        "https://science.nasa.gov/specials/apps/dial-a-moon/jsons/manifest.json"
    )

    crop_size: PositiveInt = 5
    connecting_image_path: StrictStr = str(Path(__file__).with_name("connecting.png"))

    async def get_display_image(self) -> DisplayImage:
        url = self.manifest_url
        try:
            manifest = await _get_manifest(url)
            url = _get_image_url(manifest, datetime.now(tz=timezone.utc))
            display_image = await _get_display_image(
                url=url,
                width=self.width,
                height=self.height,
                crop_size=self.crop_size,
            )

        except (httpx.HTTPError, KeyError, ValueError, OSError) as error:
            console.log(
                f"WARNING: Failed to load moon phase from {url} ({error}); using connecting image.",
                style="yellow",
            )

            display_image = get_display_image(
                bytes_image=_get_connecting_image(self.connecting_image_path),
                width=self.width,
                height=self.height,
                crop_size=self.crop_size,
            )

        return DisplayImage(bytes_image=display_image)


async def main() -> None:
    streamer = MoonPhasesStreamer(
        width=480,
        height=480,
        wait_time=600,
        rotation=180,
    )

    await streamer.run()


if __name__ == "__main__":
    asyncio.run(main())
