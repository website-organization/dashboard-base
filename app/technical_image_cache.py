import hashlib

from sqlalchemy import select

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild, WebsiteImageQuality
from app.source_preservation import SourceFunctionUnavailable
from app.technical_image_receipt import validate_technical_image


def validate_cached_technical_images(progress, policy):
    required = [entry for entry in progress.state.get("media_library", []) if entry.get("quality") == "REBUILD"]
    if not required:
        return
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    assets = database.session.scalars(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id)).all()
    by_path = {entry.path: entry for entry in assets}
    try:
        for entry in required:
            progress.verify()
            generated = by_path.get(entry["path"])
            if generated is None:
                raise MediaUnavailable("Vorbereitete technische Bilddatei fehlt: " + entry["url"])
            record = database.session.get(WebsiteImageQuality, (customer_id, generated.source_sha256, policy))
            if record is None or not isinstance(record.assessment, dict) or record.assessment.get("decision") != "REBUILD":
                raise MediaUnavailable("Unabhängiger technischer Bildnachweis fehlt: " + entry["url"])
            receipt = record.assessment.get("reconstruction")
            if not isinstance(receipt, dict):
                raise MediaUnavailable("Vollständiger technischer Bildnachweis fehlt: " + entry["url"])
            originals = [
                asset
                for asset in assets
                if asset.source_url == entry["url"]
                and asset.source_sha256 == record.source_sha256
                and asset.path != generated.path
                and asset.content is not None
                and hashlib.sha256(asset.content).hexdigest() == asset.sha256
                and asset.sha256 == receipt.get("source_content_sha256")
            ]
            if not originals:
                raise MediaUnavailable("Tatsächlich geprüftes technisches Originalbild fehlt: " + entry["url"])
            information = validate_technical_image(record, originals[0].content)
            if generated.content != record.content or generated.sha256 != record.sha256 or entry["sha256"] != record.sha256:
                raise MediaUnavailable("Vorbereitete technische Bildbytes widersprechen ihrem Nachweis: " + entry["url"])
            if [entry["width"], entry["height"]] != record.assessment["reconstruction"]["size"]:
                raise MediaUnavailable("Vorbereitete technische Bildmaße widersprechen ihrem Nachweis")
            if entry.get("source_content") is not True or entry.get("source_information") != {"source_sha256": record.source_sha256, **information}:
                raise MediaUnavailable("Vorbereitete technische Bildinformationen widersprechen ihrem Originalnachweis")
    except MediaUnavailable as error:
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="media_quality", source_media_version=None)
        raise SourceFunctionUnavailable(str(error)[:2000]) from error
