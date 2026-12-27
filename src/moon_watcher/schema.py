from pydantic import BaseModel


class DisplayImage(BaseModel):
    bytes_image: bytes
