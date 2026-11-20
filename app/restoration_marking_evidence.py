import hashlib
import re

from PIL import ImageChops

from app.agent_errors import CodexExecutionError
from app.image_comparison import comparison_fields
from app.image_quality_protocol import quality_result
from app.media_process import MediaUnavailable
from app.restoration_marking_pixels import opaque_marking_image, original_marking_patch
from app.restoration_marking_protocol import marking_regions


def validate_marking_preservation(record, original):
    try:
        assessment = record.assessment
        if (
            set(assessment) != {"decision", "kind", "preservation"}
            or assessment["decision"] != "RESTORE"
            or assessment["kind"] not in {"PORTRAIT", "PHOTO"}
        ):
            raise ValueError("Erhaltene Originalmarkierungen benötigen ihren vollständigen fotografischen Nachweis")
        receipt = assessment["preservation"]
        fields = {
            "policy",
            "source_content_sha256",
            "generated_sha256",
            "output_pixels_sha256",
            "original_size",
            "size",
            "regions",
            "fidelity",
            "quality",
        }
        if not isinstance(receipt, dict) or set(receipt) != fields or type(receipt["policy"]) is not int or receipt["policy"] != 1:
            raise ValueError("Originalmarkierungen benötigen einen vollständigen aktuellen Nachweis")
        for name in ["source_content_sha256", "generated_sha256", "output_pixels_sha256"]:
            if not isinstance(receipt[name], str) or not re.fullmatch(r"[a-f0-9]{64}", receipt[name]):
                raise ValueError("Originalmarkierungen benötigen eindeutige tatsächliche Bildstände")
        if receipt["source_content_sha256"] != hashlib.sha256(original).hexdigest():
            raise ValueError("Erhaltene Originalmarkierungen gehören zu einem anderen Originalbild")
        if not isinstance(record.content, bytes) or hashlib.sha256(record.content).hexdigest() != record.sha256:
            raise ValueError("Erhaltene Originalmarkierungen gehören zu einer anderen Ausgabe")
        source, candidate = opaque_marking_image(original), opaque_marking_image(record.content)
        for name, image in [("original_size", source), ("size", candidate)]:
            size = receipt[name]
            if not isinstance(size, list) or len(size) != 2 or any(type(side) is not int for side in size) or size != list(image.size):
                raise ValueError("Erhaltene Originalmarkierungen benötigen tatsächliche Original- und Ausgabemaße")
        if receipt["output_pixels_sha256"] != hashlib.sha256(candidate.tobytes()).hexdigest():
            raise ValueError("Gespeicherte Pixel widersprechen ihrem Originalmarkierungsnachweis")
        boxes = marking_regions({"regions": receipt["regions"]}, source.size, candidate.size)
        if not boxes:
            raise ValueError("Originalmarkierungsnachweis benötigt tatsächliche erhaltene Bereiche")
        for original_box, candidate_box in boxes:
            patch, mask = original_marking_patch(source, original_box, candidate_box)
            core = mask.point(lambda value: 255 if value == 255 else 0)
            if core.getbbox() is None:
                raise ValueError("Originalmarkierung besitzt keine vollständig erhaltene innere Fläche")
            delta = ImageChops.difference(candidate.crop(candidate_box), patch)
            if ImageChops.multiply(delta, core.convert("RGB")).getbbox() is not None:
                raise ValueError("Erhaltene Originalmarkierung widerspricht den tatsächlichen Originalpixeln")
        fidelity = receipt["fidelity"]
        if (
            not isinstance(fidelity, dict)
            or set(fidelity) != comparison_fields
            or any(type(value) is not bool or not value for value in fidelity.values())
        ):
            raise ValueError("Originalmarkierung benötigt alle bestandenen unabhängigen Bildvergleiche")
        quality = quality_result({"images": {record.sha256: receipt["quality"]}}, [record.sha256])[0]
        if quality["kind"] != assessment["kind"] or quality["decision"] not in {"KEEP", "NATIVE_SIZE"}:
            raise ValueError("Fotografie besitzt keinen bestandenen eigenständigen Schärfenachweis")
    except (CodexExecutionError, ValueError, TypeError, KeyError, OSError, AttributeError) as error:
        raise MediaUnavailable("Erhaltene Originalmarkierungen sind nicht vollständig belegt: " + str(error)) from error
