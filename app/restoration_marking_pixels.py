from io import BytesIO

from PIL import Image, ImageDraw, ImageFilter

from app.media_process import MediaUnavailable


def opaque_marking_image(content):
    with Image.open(BytesIO(content)) as image:
        image = image.convert("RGBA")
        if image.getextrema()[3] != (255, 255):
            raise MediaUnavailable("Originalmarkierungen dürfen keine transparenten Bildbereiche verändern")
        return image.convert("RGB")


def original_marking_patch(source, original_box, candidate_box):
    size = candidate_box[2] - candidate_box[0], candidate_box[3] - candidate_box[1]
    patch = source.crop(original_box).resize(size, Image.Resampling.LANCZOS)
    feather = max(2, min(8, min(size) // 16))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rectangle((feather, feather, size[0] - feather, size[1] - feather), fill=255)
    return patch, mask.filter(ImageFilter.GaussianBlur(feather / 2))
