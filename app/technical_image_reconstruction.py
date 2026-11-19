import hashlib
from types import SimpleNamespace

from app.image_quality_cli import image_quality_call
from app.image_quality_prompt import original_image_quality_prompt
from app.image_quality_protocol import quality_result, quality_schema
from app.image_restoration import restore_source_image
from app.media_process import MediaUnavailable
from app.source_information_reading import independently_read_information
from app.technical_image_receipt import technical_image_receipt, technical_image_size, validate_technical_image


def reconstruct_technical_image(progress, entry):
    source = SimpleNamespace(source_sha256=entry["source_sha256"], source_url=entry["source_url"], content=entry["content"])
    information = independently_read_information(progress, [source], image_quality_call)[source.source_sha256]
    if information["kind"] != "VISUAL_CONTENT" or information["uncertain"] or not information["texts"]:
        raise MediaUnavailable("Technische Originalabbildung benötigt vollständig bestätigte sichtbare Originalinformationen")
    progress.verify()
    content = restore_source_image(entry["content"], entry["size"], facts=information)
    if content is None:
        raise MediaUnavailable("Technische Originalabbildung besitzt keine tatsächlich erzeugte scharfe Rekonstruktion")
    progress.verify()
    digest = hashlib.sha256(content).hexdigest()
    candidate = SimpleNamespace(source_sha256=digest, source_url=entry["source_url"], content=content)
    actual = independently_read_information(progress, [candidate], image_quality_call, candidate=True)[digest]
    size = technical_image_size(content)
    metadata = [{"source_sha256": digest, "width": size[0], "height": size[1]}]
    prompt = original_image_quality_prompt(metadata, candidate=True)
    quality = quality_result(image_quality_call([content], prompt, quality_schema([digest])), [digest])[0]
    assessment = {
        "decision": "REBUILD",
        "kind": "TECHNICAL",
        "reconstruction": technical_image_receipt(entry, content, information, actual, quality),
    }
    validate_technical_image(
        SimpleNamespace(source_sha256=source.source_sha256, assessment=assessment, sha256=digest, content=content), entry["content"]
    )
    progress.verify()
    return content, assessment
