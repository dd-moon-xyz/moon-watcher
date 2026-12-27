from pathlib import Path

from pydantic import (
    BaseModel,
    Field,
    NonNegativeInt,
    PositiveFloat,
    PositiveInt,
)


class Settings(BaseModel, frozen=True):
    size: tuple[PositiveInt, PositiveInt] = (480, 480)
    rotation: int = 180
    crop: NonNegativeInt = 5
    pin: NonNegativeInt = 19
    brightness: NonNegativeInt = Field(default=255, le=255)
    poll_seconds: PositiveFloat = 0.2
    retry_seconds: PositiveInt = 600
    attempts: PositiveInt = 5
    manifest_ttl: PositiveInt = 86400
    manifest_limit: PositiveInt = 1024 * 1024
    image_limit: PositiveInt = 5 * 1024 * 1024
    max_dimension: PositiveInt = 2048
    manifest_url: str = (
        "https://science.nasa.gov/specials/apps/dial-a-moon/jsons/manifest.json"
    )

    cache_days: PositiveInt = 30
    max_concurrency: PositiveInt = 3
    cache: Path = Path.home() / ".cache/moon-watcher/frames"
    connecting: Path = Path(__file__).with_name("connecting.png")
