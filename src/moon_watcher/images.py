import io
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from .config import Settings


def decode(data: bytes, settings: Settings) -> Image.Image:
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG")) as image:
        w, h = image.size
        crop = settings.crop
        if max(w, h) > settings.max_dimension or min(w, h) <= crop * 2:
            raise ValueError(f"Unexpected image dimensions {w}x{h}")

        image.load()
        return image


def prepare(data: bytes, settings: Settings) -> bytes:
    image = decode(data, settings)
    w, h = image.size
    crop = settings.crop
    box = (crop, crop, w - crop, h - crop)
    return image.resize(settings.size, box=box).convert("RGB").tobytes()


def persist(data: bytes, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / path.name
        temporary.write_bytes(data)
        temporary.replace(path)
