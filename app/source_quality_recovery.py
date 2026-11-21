import hashlib

from sqlalchemy import select

from app.database import database
from app.image_quality_cache import assess_images, image_dimensions, image_quality_policy
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild, WebsiteImageQuality
from app.source_cms_variants import cms_quality_candidate
from app.source_function_inventory import inventory_digest
from app.source_image_urls import source_image_urls
from app.source_image_variant_candidates import larger_image_candidate
from app.source_image_variant_evidence import assess_variant_record, validate_variant_record, variant_identity, variant_program_sha256
from app.source_preservation import SourceFunctionUnavailable
from app.source_quality_candidate import original_candidate_asset


def recover_quality_variant(progress):
    failure = progress.state.get("source_image_failure")
    if not isinstance(failure, dict):
        return False
    original_url = failure.get("source_url")
    if (
        progress.state.get("source_review_step") != "media_quality"
        or not isinstance(original_url, str)
        or original_url not in source_image_urls(progress.state["source"])
        or not (candidate_url := cms_quality_candidate(original_url))
    ):
        return False
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    quality = database.session.get(WebsiteImageQuality, (customer_id, failure["source_sha256"], image_quality_policy))
    if quality is None or quality.assessment.get("decision") != "AUTHENTIC_REQUIRED":
        return False
    attempts = progress.state.get("source_quality_recovery", {})
    if original_url in attempts and attempts[original_url].get("status") not in {"REQUESTED", "CAPTURED"}:
        return False
    original = database.session.scalar(
        select(WebsiteAsset).where(
            WebsiteAsset.build_id == progress.build_id,
            WebsiteAsset.source_url == original_url,
            WebsiteAsset.path.like("assets/original-%"),
            ~WebsiteAsset.path.like("%-sharp.%"),
        )
    )
    if original is None or original.source_sha256 != failure["source_sha256"]:
        raise MediaUnavailable("Originalvarianten-Suche benötigt ihre eigene tatsächlich abgewiesene Bilddatei")
    previous = attempts.get(original_url, {})
    if previous and (
        previous.get("source_sha256") != inventory_digest(progress.state["source"])
        or previous.get("original_content_sha256") != original.sha256
        or previous.get("candidate_url") != candidate_url
    ):
        raise MediaUnavailable("Originalvarianten-Wiederaufnahme widerspricht ihrer unveränderten ursprünglichen Eingabe")
    if hashlib.sha256(original.content).hexdigest() != original.sha256:
        raise MediaUnavailable("Abgewiesenes Originalbild wurde vor der Variantenprüfung verändert")
    attempt = {
        **previous,
        "source_sha256": inventory_digest(progress.state["source"]),
        "original_content_sha256": original.sha256,
        "candidate_url": candidate_url,
        "status": "REQUESTED",
    }

    def save(status, **values):
        attempt.update(status=status, **values)
        progress.save("SOURCE_VARIANTS", source_quality_recovery={**attempts, original_url: dict(attempt)})

    save("REQUESTED")
    try:
        candidate = original_candidate_asset(progress, original, candidate_url, attempt.get("candidate_sha256"))
        content = candidate.content
        save("CAPTURED", candidate_sha256=candidate.sha256)
        size = image_dimensions(content)
        dimensions = {original_url: image_dimensions(original.content), candidate_url: size}
        if not larger_image_candidate(original, candidate, dimensions):
            raise MediaUnavailable("Authentische Originalvariante besitzt keine belegbare zusätzliche Bildauflösung")
        entry = {"source_url": candidate_url, "source_sha256": candidate.source_sha256, "content": content, "size": size}
        assessed = assess_images(progress, [{**entry, "mandatory_quality": True}])[candidate.source_sha256]
        if assessed is None or assessed.assessment["decision"] not in {"KEEP", "NATIVE_SIZE"}:
            raise MediaUnavailable("Authentische Originalvariante benötigt ihre eigene bestandene Schärfenprüfung")
        identity = variant_identity(original, candidate)
        state = progress.state.get("source_image_variants", {})
        if state.get("policy") != 2 or state.get("program_sha256") != variant_program_sha256():
            raise MediaUnavailable("Originalvarianten-Suche benötigt ihre aktuelle eigene Variantenprüfung")
        records = dict(state["records"])
        key = inventory_digest(identity)
        record = records.get(key)
        if record is None:
            record = assess_variant_record(progress, original, candidate, identity)
            records[key] = record
            progress.save("SOURCE_VARIANTS", source_image_variants={**state, "records": records})
        if not validate_variant_record(record, identity):
            raise MediaUnavailable("Authentische Originalvariante besitzt keinen vollständigen unabhängigen Identitäts- und Informationsnachweis")
        save("PREPARED", candidate_sha256=candidate.sha256, variant_record_sha256=record["sha256"])
        return True
    except (MediaUnavailable, SourceFunctionUnavailable) as error:
        save("REJECTED", reason=str(error)[:2000])
        return False


def prepare_with_quality_recovery(progress, prepare):
    while True:
        try:
            return prepare()
        except SourceFunctionUnavailable:
            if not recover_quality_variant(progress):
                raise
