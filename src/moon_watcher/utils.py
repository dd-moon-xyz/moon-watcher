import io

from PIL import Image


def crop_image(image: Image.Image, w_crop: int, h_crop: int) -> Image.Image:
    w, h = image.size
    return image.crop(
        (
            w_crop,
            h_crop,
            w - w_crop,
            h - h_crop,
        )
    )


def get_display_image(
    bytes_image: bytes,
    width: int,
    height: int,
    max_width: int = 480,
    max_height: int = 480,
    crop_size: int | None = None,
) -> bytes:
    display_image = Image.new(
        "RGB",
        (max_width, max_height),
        color=(0, 0, 0),
    )

    pil_image = Image.open(io.BytesIO(bytes_image))
    if crop_size is not None:
        pil_image = crop_image(
            image=pil_image, w_crop=crop_size, h_crop=crop_size
        )

    core_image = pil_image.resize((width, height))
    x_offset = (display_image.width - core_image.width) // 2
    y_offset = (display_image.height - core_image.height) // 2

    display_image.paste(core_image, (x_offset, y_offset))

    binary_output = io.BytesIO()
    display_image.save(binary_output, format="PNG")

    return binary_output.getvalue()
