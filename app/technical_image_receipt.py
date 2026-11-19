import hashlib
import re
from io import BytesIO

from PIL import Image

from app.agent_errors import CodexExecutionError
from app.image_comparison import comparison_fields
from app.image_information_protocol import image_information_result
from app.image_quality_protocol import quality_result
from app.media_process import MediaUnavailable
from app.source_information_reading import matching_information


def technical_image_size(content):
    with Image.open(BytesIO(content)) as image:
        return list(image.size)


def technical_image_receipt(entry, content, original_information, candidate_information, quality):
    return {
        "policy": 1,
        "source_sha256": entry["source_sha256"],
        "source_content_sha256": hashlib.sha256(entry["content"]).hexdigest(),
        "sha256": hashlib.sha256(content).hexdigest(),
        "original_size": list(entry["size"]),
        "size": technical_image_size(content),
        "original_information": original_information,
        "candidate_information": candidate_information,
        "fidelity": {name: True for name in comparison_fields},
        "quality": quality,
    }


def validate_technical_image(record, original):
    try:
        assessment = record.assessment
        if set(assessment) != {"decision", "kind", "reconstruction"} or (assessment["decision"], assessment["kind"]) != ("REBUILD", "TECHNICAL"):
            raise ValueError("Technische Rekonstruktion benötigt ihren vollständigen unabhängigen Nachweis")
        value = assessment["reconstruction"]
        fields = {"policy", "source_sha256", "source_content_sha256", "sha256", "original_size", "size"}
        if not isinstance(value, dict) or set(value) != fields | {"original_information", "candidate_information", "fidelity", "quality"}:
            raise ValueError("Technischer Bildnachweis besitzt fehlende oder fremde Felder")
        if type(value["policy"]) is not int or value["policy"] != 1:
            raise ValueError("Technischer Bildnachweis benötigt seine aktuelle Prüfversion")
        for name in ["source_sha256", "source_content_sha256", "sha256"]:
            if not isinstance(value[name], str) or not re.fullmatch(r"[a-f0-9]{64}", value[name]):
                raise ValueError("Technischer Bildnachweis benötigt eindeutige tatsächliche Bildstände")
        if value["source_sha256"] != record.source_sha256 or value["source_content_sha256"] != hashlib.sha256(original).hexdigest():
            raise ValueError("Technischer Bildnachweis gehört zu einem anderen Originalbild")
        if not isinstance(record.content, bytes) or value["sha256"] != record.sha256 or hashlib.sha256(record.content).hexdigest() != record.sha256:
            raise ValueError("Technischer Bildnachweis gehört zu einer anderen Ausgabe")
        if value["sha256"] == value["source_content_sha256"]:
            raise ValueError("Technische Rekonstruktion benötigt eine tatsächlich veränderte unabhängig geprüfte Bildvariante")
        for key, content in [("original_size", original), ("size", record.content)]:
            size = value[key]
            if not isinstance(size, list) or len(size) != 2 or any(type(side) is not int or side < 1 for side in size):
                raise ValueError("Technischer Bildnachweis benötigt tatsächliche ursprüngliche und neue Pixelmaße")
            if size != technical_image_size(content):
                raise ValueError("Technische Bildmaße widersprechen den tatsächlich gespeicherten Bildbytes")
        information = value["original_information"]
        candidate = value["candidate_information"]
        for digest, item in [(value["source_sha256"], information), (value["sha256"], candidate)]:
            parsed = image_information_result({"images": {digest: item}}, [digest])[digest]
            if parsed["kind"] != "VISUAL_CONTENT" or parsed["uncertain"] or not parsed["texts"]:
                raise ValueError("Technische Bildinformationen sind nicht vollständig unabhängig bestätigt")
        if not matching_information({"original": information}, {"original": candidate}):
            raise ValueError("Technische Bildinformationen stimmen nicht vollständig mit dem Original überein")
        fidelity = value["fidelity"]
        if (
            not isinstance(fidelity, dict)
            or set(fidelity) != comparison_fields
            or any(type(item) is not bool or not item for item in fidelity.values())
        ):
            raise ValueError("Technische Rekonstruktion benötigt alle tatsächlich bestandenen visuellen Vergleiche")
        quality = quality_result({"images": {value["sha256"]: value["quality"]}}, [value["sha256"]])[0]
        if quality["kind"] != "TECHNICAL" or quality["decision"] not in {"KEEP", "NATIVE_SIZE"}:
            raise ValueError("Technische Rekonstruktion besitzt keinen bestandenen eigenständigen Schärfenachweis")
        return information
    except (CodexExecutionError, ValueError, TypeError, KeyError, OSError, AttributeError) as error:
        raise MediaUnavailable("Technische Bildrekonstruktion ist nicht vollständig belegt: " + str(error)) from error
