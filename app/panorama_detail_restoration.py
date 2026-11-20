import hashlib
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from app.image_comparison import compare_restoration, comparison_fields
from app.image_quality_cli import image_quality_call
from app.media_process import MediaUnavailable
from app.panorama_detail_regions import detail_region_prompt, detail_region_schema, panorama_detail_boxes, panorama_detail_outline
from app.restoration_marking_pixels import opaque_marking_image


def detail_mask(size, outline):
    mask = Image.new("L", (size[0] * 3, size[1] * 3))
    ImageDraw.Draw(mask).polygon([(x * 3, y * 3) for x, y in outline], fill=255)
    return mask.resize(size, Image.Resampling.LANCZOS)


def original_detail_tones(source, candidate):
    detail = ImageChops.subtract(candidate, candidate.filter(ImageFilter.GaussianBlur(3)), offset=128)
    return ImageChops.add(source.filter(ImageFilter.GaussianBlur(3)), detail, offset=-128)


def restore_panorama_details(original, restore):
    source = opaque_marking_image(original)
    value = image_quality_call([original], detail_region_prompt, detail_region_schema)
    boxes = panorama_detail_boxes(value, source.size)
    if not boxes:
        return None
    output = source.copy()
    patches = []
    for box, region in zip(boxes, value["regions"], strict=True):
        patch = source.crop(box)
        stream = BytesIO()
        patch.save(stream, format="PNG")
        candidate = restore(stream.getvalue(), patch.size)
        if candidate is None:
            raise MediaUnavailable("Das fotografische Panoramadetail besitzt keine unabhängig bestätigte Restaurierung")
        restored = opaque_marking_image(candidate)
        if restored.width != restored.height or restored.width < max(1024, patch.width):
            raise MediaUnavailable("Das generierte Panoramadetail benötigt ausreichend hohe unverzerrte quadratische Auflösung")
        restored = restored.resize(patch.size, Image.Resampling.LANCZOS)
        restored = original_detail_tones(patch, restored)
        verified_patch = BytesIO()
        restored.save(verified_patch, format="PNG")
        if not compare_restoration(stream.getvalue(), verified_patch.getvalue()):
            raise MediaUnavailable("Das scharfe Panoramadetail erhält ursprüngliche Farben und Bildinformationen nicht")
        outline = [(x - box[0], y - box[1]) for x, y in panorama_detail_outline(region, source.size)]
        output.paste(restored, box, detail_mask(patch.size, outline))
        patches.append(hashlib.sha256(candidate).hexdigest())
    stream = BytesIO()
    output.save(stream, format="PNG")
    content = stream.getvalue()
    if not compare_restoration(original, content):
        raise MediaUnavailable("Panorama-Detailrestaurierung besteht den vollständigen unabhängigen Originalvergleich nicht")
    receipt = {
        "version": 3,
        "tone_policy": 1,
        "source_sha256": hashlib.sha256(original).hexdigest(),
        "output_pixels_sha256": hashlib.sha256(output.tobytes()).hexdigest(),
        "size": list(source.size),
        "regions": value["regions"],
        "patches": patches,
        "fidelity": dict.fromkeys(comparison_fields, True),
    }
    return content, receipt
