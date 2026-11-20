import hashlib
import re

from PIL import Image, ImageChops

from app.image_comparison import comparison_fields
from app.media_process import MediaUnavailable
from app.panorama_detail_regions import panorama_detail_boxes, panorama_detail_outline
from app.panorama_detail_restoration import detail_mask
from app.restoration_marking_pixels import opaque_marking_image


def validate_panorama_details(record, original):
    try:
        assessment = record.assessment
        if set(assessment) != {"decision", "kind", "detail_restoration"} or assessment["decision"] != "RESTORE" or assessment["kind"] != "PHOTO":
            raise ValueError("Detailrestaurierung ist ausschließlich für tatsächliche fotografische Panoramaflächen zulässig")
        value = assessment["detail_restoration"]
        fields = {"version", "tone_policy", "source_sha256", "output_pixels_sha256", "size", "regions", "patches", "fidelity"}
        if not isinstance(value, dict) or set(value) != fields or type(value["version"]) is not int or value["version"] != 3:
            raise ValueError("Vollständiger aktueller Detailrestaurierungsnachweis fehlt")
        if type(value["tone_policy"]) is not int or value["tone_policy"] != 1:
            raise ValueError("Detailrestaurierung benötigt die aktuelle Erhaltung ursprünglicher Farbtöne")
        if value["source_sha256"] != hashlib.sha256(original).hexdigest():
            raise ValueError("Detailrestaurierung gehört zu einem anderen Original")
        if not isinstance(record.content, bytes) or hashlib.sha256(record.content).hexdigest() != record.sha256:
            raise ValueError("Detailrestaurierung gehört zu anderen Ausgabebytes")
        source, output = opaque_marking_image(original), opaque_marking_image(record.content)
        if source.size != output.size or value["size"] != list(source.size):
            raise ValueError("Detailrestaurierung muss die vollständige tatsächliche Originalauflösung erhalten")
        if value["output_pixels_sha256"] != hashlib.sha256(output.tobytes()).hexdigest():
            raise ValueError("Detailnachweis widerspricht seinen tatsächlichen Bildpixeln")
        boxes = panorama_detail_boxes({"regions": value["regions"]}, source.size)
        if not boxes or not isinstance(value["patches"], list) or len(value["patches"]) != len(boxes):
            raise ValueError("Detailrestaurierung benötigt jede tatsächliche generierte Detailreferenz")
        if any(not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest) for digest in value["patches"]):
            raise ValueError("Detailrestaurierung benötigt eindeutige tatsächlich generierte Detailstände")
        allowed = Image.new("L", source.size)
        for box, region in zip(boxes, value["regions"], strict=True):
            outline = [(x - box[0], y - box[1]) for x, y in panorama_detail_outline(region, source.size)]
            allowed.paste(detail_mask((box[2] - box[0], box[3] - box[1]), outline), box)
        mask = ImageChops.invert(allowed.point(lambda value: 255 if value else 0))
        delta = ImageChops.difference(source, output)
        if ImageChops.multiply(delta, mask.convert("RGB")).getbbox() is not None:
            raise ValueError("Detailrestaurierung verändert geschützte Originalpixel außerhalb der bestätigten Detailbereiche")
        fidelity = value["fidelity"]
        if (
            not isinstance(fidelity, dict)
            or set(fidelity) != comparison_fields
            or any(type(result) is not bool or not result for result in fidelity.values())
        ):
            raise ValueError("Detailrestaurierung benötigt jeden bestandenen unabhängigen vollständigen Bildvergleich")
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as error:
        raise MediaUnavailable("Fotografische Panorama-Detailrestaurierung ist nicht vollständig belegt: " + str(error)) from error
