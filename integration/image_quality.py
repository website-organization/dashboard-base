from io import BytesIO

from PIL import Image


def own_quality_image(size):
    output = BytesIO()
    Image.new("RGB", size, (15, 60, 120)).save(output, format="PNG")
    return output.getvalue()
