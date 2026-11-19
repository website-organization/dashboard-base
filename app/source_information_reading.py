import re
import unicodedata
from io import BytesIO

from PIL import Image

from app.image_information_protocol import image_information_result, image_information_schema, original_image_information_prompt
from app.media_process import MediaUnavailable


def enlarged_information_image(content, factor):
    with Image.open(BytesIO(content)) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise MediaUnavailable("Animierte Originalgrafik benötigt eine vollständige gesonderte Informationsprüfung")
        scale = max(1, min(factor, 2048 // max(image.size)))
        if scale == 1:
            return content
        output = BytesIO()
        image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST).save(output, format="PNG")
        return output.getvalue()


def information_line(value):
    text = " ".join(unicodedata.normalize("NFKC", value).split())
    text = text.translate(str.maketrans({"–": "-", "−": "-", "‐": "-", "‑": "-"}))
    text = re.sub(r"\s*-\s*", "-", text)
    text = re.sub(r"(?<=\d)\s*°\s*([CF])\b", r"°\1", text)
    return re.sub(r"^(Tel(?:efon)?|Fax)\.?\s*(?:[-:]\s*)?(?=[(+0-9])", r"\1. ", text)


def matching_information(first, second):
    for digest, original in first.items():
        confirmed = second.get(digest)
        if not confirmed or original["uncertain"] or confirmed["uncertain"] or original["kind"] != confirmed["kind"]:
            return False
        if [information_line(value) for value in original["texts"]] != [information_line(value) for value in confirmed["texts"]]:
            return False
    return set(first) == set(second)


def independently_read_information(progress, assets, read, candidate=False):
    digests = [asset.source_sha256 for asset in assets]
    metadata = [{"source_sha256": asset.source_sha256, "url": asset.source_url} for asset in assets]
    pixels = "candidate pixels, possibly generated" if candidate else "original pixels, never generated restorations"
    prompt = original_image_information_prompt(metadata, candidate=candidate) + (
        f" Inputs contain only nearest-neighbor enlarged {pixels}. "
        "Read every letter independently; do not replace unusual names or street names with more common words."
    )
    for _ in range(2):
        readings = []
        for factor in [4, 6]:
            progress.verify()
            images = [enlarged_information_image(asset.content, factor) for asset in assets]
            readings.append(image_information_result(read(images, prompt, image_information_schema(digests)), digests))
        progress.verify()
        if matching_information(*readings):
            return readings[1]
    raise MediaUnavailable("Unabhängige Original-Bildlesungen widersprechen sich oder enthalten noch unlesbare Informationen")
