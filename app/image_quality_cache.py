from io import BytesIO

from PIL import Image

image_quality_policy = 7


def image_dimensions(content):
    with Image.open(BytesIO(content)) as image:
        return image.size
