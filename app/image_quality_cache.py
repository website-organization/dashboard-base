import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import func, select

from app.banner_information import banner_text_replacement
from app.database import database
from app.image_quality_cli import image_quality_call
from app.image_quality_failure import require_authentic_image, unavailable_source_image
from app.image_quality_prompt import original_image_quality_prompt
from app.image_quality_protocol import original_size_record, quality_result, quality_schema
from app.image_restoration import restoration_geometry_valid, restore_source_image
from app.media_formats import verified_image
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild, WebsiteImageQuality
from app.panorama_detail_evidence import validate_panorama_details
from app.restoration_marking_evidence import validate_marking_preservation
from app.source_information_reading import enlarged_information_image
from app.technical_image_receipt import validate_technical_image
from app.technical_image_reconstruction import reconstruct_technical_image

image_quality_policy = 7


def image_dimensions(content):
    with Image.open(BytesIO(content)) as image:
        return image.size


def assessed_restoration(progress, entry, assessment):
    try:
        preservation, details = {}, {}
        options = {"portrait": True, "preservation": preservation} if assessment["kind"] == "PORTRAIT" else {}
        if assessment["kind"] == "BANNER" and entry.get("source_information", {}).get("kind") == "VISUAL_CONTENT":
            options["facts"] = entry["source_information"]
        if assessment["kind"] == "PHOTO" and entry.get("panorama_restore") is True:
            options = {"preserve_markings": True, "preservation": preservation, "details": details}
        content = restore_source_image(entry["content"], entry["size"], **options)
        if content is None:
            raise MediaUnavailable("Die erforderliche scharfe Bildvariante fehlt")
        if preservation:
            assessment["preservation"] = preservation
        if details:
            assessment["detail_restoration"] = details
        return content
    except MediaUnavailable as error:
        database.session.rollback()
        unavailable_source_image(progress, entry, str(error))


def store_image_assessment(progress, customer_id, entry, assessment):
    assessment = dict(assessment)
    content = None
    if assessment["decision"] == "RESTORE":
        content = assessed_restoration(progress, entry, assessment)
    elif assessment["decision"] == "REBUILD":
        try:
            content, assessment = reconstruct_technical_image(progress, entry)
        except MediaUnavailable as error:
            database.session.rollback()
            unavailable_source_image(progress, entry, str(error))
    progress.verify(lock=True)
    total = database.session.scalar(
        select(func.coalesce(func.sum(func.octet_length(WebsiteImageQuality.content)), 0)).where(WebsiteImageQuality.customer_id == customer_id)
    )
    if content and total + len(content) > 50 * 1024 * 1024:
        raise MediaUnavailable("Persistenter Bild-Zwischenspeicher überschreitet die Kundengrenze")
    record = WebsiteImageQuality(
        customer_id=customer_id,
        source_sha256=entry["source_sha256"],
        policy=image_quality_policy,
        assessment=assessment,
        sha256=hashlib.sha256(content).hexdigest() if content else None,
        content=content,
    )
    database.session.add(record)
    database.session.commit()
    require_authentic_image(progress, entry, assessment)
    return record


def assess_images(progress, entries, bounded_originals=()):
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    pending, records = [], {}
    for entry in entries:
        digest = entry["source_sha256"]
        if digest in records or any(item["source_sha256"] == digest for item in pending):
            continue
        record = database.session.get(WebsiteImageQuality, (customer_id, digest, image_quality_policy))
        if original_size_record(record, digest, bounded_originals):
            records[digest] = record
            continue
        if record:
            if banner_text_replacement(progress, entry, record.assessment):
                records[digest] = None
                continue
            if isinstance(record.assessment, dict) and record.assessment.get("decision") == "REBUILD":
                validate_technical_image(record, entry["content"])
            elif isinstance(record.assessment, dict) and "detail_restoration" in record.assessment:
                validate_panorama_details(record, entry["content"])
            elif isinstance(record.assessment, dict) and "preservation" in record.assessment:
                validate_marking_preservation(record, entry["content"])
            else:
                quality_result({"images": {digest: record.assessment}}, [digest])
            require_authentic_image(progress, entry, record.assessment)
            records[digest] = record
        elif entry.get("mandatory_quality") is True or min(entry["size"]) >= 48 and max(entry["size"]) >= 128:
            pending.append(entry)
    while pending:
        batch, size = [], 0
        while pending and len(batch) < 8 and size + len(pending[0]["content"]) <= 40 * 1024 * 1024:
            entry = pending.pop(0)
            batch.append(entry)
            size += len(entry["content"])
        progress.verify()
        digests = [entry["source_sha256"] for entry in batch]
        metadata = [{"source_sha256": entry["source_sha256"], "width": entry["size"][0], "height": entry["size"][1]} for entry in batch]
        prompt = original_image_quality_prompt(metadata)
        references = [enlarged_information_image(entry["content"], 1) for entry in batch]
        assessments = quality_result(image_quality_call(references, prompt, quality_schema(digests)), digests)
        for entry, assessment in zip(batch, assessments, strict=True):
            progress.verify()
            records[entry["source_sha256"]] = (
                None if banner_text_replacement(progress, entry, assessment) else store_image_assessment(progress, customer_id, entry, assessment)
            )
    return records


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
