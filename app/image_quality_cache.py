import hashlib
from io import BytesIO

from PIL import Image

from app.image_restoration import restoration_geometry_valid
from app.media_formats import verified_image
from app.media_process import MediaUnavailable
from app.panorama_detail_evidence import validate_panorama_details
from app.restoration_marking_evidence import validate_marking_preservation
from app.technical_image_receipt import validate_technical_image

image_quality_policy = 7


def image_dimensions(content):
    with Image.open(BytesIO(content)) as image:
        return image.size


def selected_image(record, original):
    if record is not None and record.assessment["decision"] == "AUTHENTIC_REQUIRED":
        raise MediaUnavailable("Unscharfe technische Originalabbildung benötigt eine geprüfte scharfe authentische Variante")
    if record is None or record.assessment["decision"] not in {"RESTORE", "REBUILD"}:
        return None, original, image_dimensions(original)
    content = record.content
    if content is None or hashlib.sha256(content).hexdigest() != record.sha256:
        raise MediaUnavailable("Gespeicherte Bildrestaurierung fehlt oder wurde verändert")
    extension, mime, content = verified_image(content)
    if extension != ".png" or mime != "image/png":
        raise MediaUnavailable("Gespeicherte Bildrestaurierung ist kein geprüftes PNG")
    size = image_dimensions(content)
    if record.policy != image_quality_policy or not restoration_geometry_valid(size, image_dimensions(original)):
        raise MediaUnavailable("Gespeicherte Bildrestaurierung benötigt die aktuelle Prüfung des vollständigen Originalformats")
    if record.assessment["decision"] == "REBUILD":
        validate_technical_image(record, original)
    elif "detail_restoration" in record.assessment:
        validate_panorama_details(record, original)
    elif "preservation" in record.assessment:
        validate_marking_preservation(record, original)
    return ".png", content, size
