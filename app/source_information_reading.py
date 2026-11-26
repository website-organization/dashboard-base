import json
import re
import unicodedata
from io import BytesIO

from PIL import Image

from app.image_information_protocol import image_information_result, image_information_schema, original_image_information_prompt
from app.media_process import MediaUnavailable
from app.source_information_conflict import ImageInformationConflict


def enlarged_information_image(content, factor):
    with Image.open(BytesIO(content)) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise MediaUnavailable("Animierte Originalgrafik benötigt eine vollständige gesonderte Informationsprüfung")
        scale = max(1, min(factor, 2048 // max(image.size)))
        rgba = image.convert("RGBA")
        transparent = rgba.getchannel("A").getextrema()[0] < 255
        if scale == 1 and not transparent:
            return content
        output = BytesIO()
        size = (image.width * scale, image.height * scale)
        if transparent:
            if size[0] * size[1] * 2 > 40000000:
                raise MediaUnavailable("Transparente Originalgrafik benötigt kleinere vollständige Vergleichsansichten")
            enlarged = rgba.resize(size, Image.Resampling.NEAREST)
            visible = Image.new("RGB", (size[0] * 2, size[1]))
            for index, color in enumerate(["white", "black"]):
                background = Image.new("RGBA", size, color)
                visible.paste(Image.alpha_composite(background, enlarged).convert("RGB"), (index * size[0], 0))
        else:
            visible = image.resize(size, Image.Resampling.NEAREST)
        visible.save(output, format="PNG")
        return output.getvalue()


def information_line(value):
    text = " ".join(unicodedata.normalize("NFKC", value).split())
    text = text.translate(str.maketrans({"–": "-", "−": "-", "‐": "-", "‑": "-"}))
    text = re.sub(r"\s*-\s*", "-", text)
    text = re.sub(r"(?<=\d)\s*°\s*([CF])\b", r"°\1", text)
    return re.sub(r"\b(Tel(?:efon)?|Fax)\.?\s*(?:[-:]\s*)?(?=[(+0-9])", r"\1. ", text)


def matching_information(first, second):
    for digest, original in first.items():
        confirmed = second.get(digest)
        if not confirmed or original["uncertain"] or confirmed["uncertain"] or original["kind"] != confirmed["kind"]:
            return False
        if information_line(" ".join(original["texts"])) != information_line(" ".join(confirmed["texts"])):
            return False
    return set(first) == set(second)


def independently_read_information(progress, assets, read, candidate=False, text_only=False, enlargement_factors=(4, 6)):
    if (
        len(enlargement_factors) != 2
        or len(set(enlargement_factors)) != 2
        or any(type(value) is not int or not 1 <= value <= 8 for value in enlargement_factors)
    ):
        raise ValueError("Bildlesungen benötigen zwei verschiedene begrenzte Vergrößerungsfaktoren")
    pixels = "candidate pixels, possibly generated" if candidate else "original pixels, never generated restorations"
    instructions = (
        f" Inputs contain only nearest-neighbor enlarged {pixels}. "
        "Transparent graphics are shown twice side by side on white and black, using the same unchanged source pixels and alpha. "
        "These backgrounds are inspection aids, not new source information. Read both halves; transcribe each original line only once. "
        "Read every letter independently; do not replace unusual names or street names with more common words."
    )
    pending, confirmed = list(assets), {}
    state = getattr(progress, "state", {})
    previous = {digest: entry["readings"] for digest, entry in state.get("source_information_findings", {}).items()}
    for _ in range(2):
        digests = [asset.source_sha256 for asset in pending]
        metadata = [{"source_sha256": asset.source_sha256, "url": asset.source_url} for asset in pending]
        prompt = original_image_information_prompt(metadata, candidate=candidate) + instructions
        unresolved = {digest: previous[digest] for digest in digests if digest in previous}
        if unresolved:
            prompt += " Previous readings disagreed. Reinspect the pixels independently; do not copy a reading or invent agreement. " + json.dumps(
                unresolved, ensure_ascii=False
            )
        readings = []
        for factor in enlargement_factors:
            progress.verify()
            images = [enlarged_information_image(asset.content, factor) for asset in pending]
            reading = image_information_result(read(images, prompt, image_information_schema(digests)), digests)
            if text_only and any(value["kind"] != "TEXT_GRAPHIC" for value in reading.values()):
                return None
            readings.append(reading)
        progress.verify()
        confirmed.update(
            {digest: readings[1][digest] for digest in digests if matching_information(*[{digest: reading[digest]} for reading in readings])}
        )
        pending = [asset for asset in pending if asset.source_sha256 not in confirmed]
        if not pending:
            return confirmed
        previous.update({asset.source_sha256: [reading[asset.source_sha256] for reading in readings] for asset in pending})
    raise ImageInformationConflict(pending, readings, confirmed)
