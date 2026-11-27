from io import BytesIO

from PIL import Image


def image_dimensions(content):
    with Image.open(BytesIO(content)) as image:
        return image.size
