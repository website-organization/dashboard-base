import hashlib

from sqlalchemy import select

from app.agent_errors import CodexExecutionError
from app.database import database
from app.image_quality_cache import selected_image
from app.image_quality_protocol import quality_result
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild, WebsiteImageQuality
from app.source_original_display import original_display_receipts
from app.source_preservation import SourceFunctionUnavailable
from app.technical_image_receipt import validate_technical_image
from app.text_graphic_evidence import validate_text_graphic_evidence


def validate_cached_image_evidence(progress, policy):
    required = [
        entry
        for entry in progress.state.get("media_library", [])
        if entry.get("quality") in {"REBUILD", "RESTORE", "TEXT_GRAPHIC", "ORIGINAL_SIZE"}
        or entry.get("source_information", {}).get("kind") == "VISUAL_CONTENT"
    ]
    if not required:
        return
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    assets = database.session.scalars(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id)).all()
    by_path = {entry.path: entry for entry in assets}
    try:
        receipts = original_display_receipts(progress, assets) if any(entry["quality"] == "ORIGINAL_SIZE" for entry in required) else {}
        for entry in required:
            progress.verify()
            generated = by_path.get(entry["path"])
            if generated is None:
                raise MediaUnavailable("Vorbereitete unabhängig geprüfte Bilddatei fehlt: " + entry["url"])
            if entry["quality"] == "ORIGINAL_SIZE":
                receipt = receipts.get(entry["url"])
                if receipt is None or entry.get("original_display") != receipt or generated.sha256 != receipt["content_sha256"]:
                    raise MediaUnavailable("Unvergrößertes Originalbild besitzt keinen unveränderten eigenen Größenbeleg")
                if entry["sha256"] != generated.sha256 or [entry["width"], entry["height"]] != receipt["pixels"]:
                    raise MediaUnavailable("Unvergrößertes Originalbild widerspricht seinen gesicherten Bildbytes oder Maßen")
                if generated.content is None or hashlib.sha256(generated.content).hexdigest() != receipt["content_sha256"]:
                    raise MediaUnavailable("Unvergrößerte Original-Bildbytes wurden nach ihrer Sicherung verändert")
                continue
            if entry["quality"] == "TEXT_GRAPHIC":
                validate_text_graphic_evidence(entry, generated, customer_id)
                continue
            if entry.get("source_information", {}).get("kind") == "VISUAL_CONTENT":
                validate_text_graphic_evidence(entry, generated, customer_id, "VISUAL_CONTENT")
            record = database.session.get(WebsiteImageQuality, (customer_id, generated.source_sha256, policy))
            if record is None or not isinstance(record.assessment, dict) or record.assessment.get("decision") != entry["quality"]:
                raise MediaUnavailable("Unabhängiger vorbereiteter Bildnachweis fehlt: " + entry["url"])
            if entry["quality"] in {"KEEP", "NATIVE_SIZE"}:
                quality_result({"images": {record.source_sha256: record.assessment}}, [record.source_sha256])
                _, content, size = selected_image(record, generated.content)
                if generated.sha256 != generated.source_sha256 or generated.content != content or [entry["width"], entry["height"]] != list(size):
                    raise MediaUnavailable("Native informative Bilddatei stimmt nicht mit ihrem geprüften Original überein")
                continue
            originals = [
                asset
                for asset in assets
                if asset.source_url == entry["url"]
                and asset.source_sha256 == record.source_sha256
                and asset.path != generated.path
                and asset.content is not None
                and hashlib.sha256(asset.content).hexdigest() == asset.sha256
            ]
            if not originals:
                raise MediaUnavailable("Tatsächlich geprüftes Originalbild fehlt: " + entry["url"])
            _, content, size = selected_image(record, originals[0].content)
            if generated.content != content or generated.sha256 != record.sha256 or entry["sha256"] != record.sha256:
                raise MediaUnavailable("Vorbereitete Bildbytes widersprechen ihrem unabhängigen Nachweis: " + entry["url"])
            if [entry["width"], entry["height"]] != list(size):
                raise MediaUnavailable("Vorbereitete Bildmaße widersprechen ihrem unabhängigen Nachweis")
            if entry["quality"] == "REBUILD":
                information = validate_technical_image(record, originals[0].content)
                expected = {"source_sha256": record.source_sha256, **information}
                if entry.get("source_content") is not True or entry.get("source_information") != expected:
                    raise MediaUnavailable("Vorbereitete technische Bildinformationen widersprechen ihrem Originalnachweis")
    except (CodexExecutionError, MediaUnavailable, ValueError) as error:
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="media_quality", source_media_version=None)
        raise SourceFunctionUnavailable(str(error)[:2000]) from error
