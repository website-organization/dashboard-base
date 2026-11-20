import hashlib
from types import SimpleNamespace

from app.database import database
from app.image_quality_failure import unavailable_source_image
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild, WebsiteImageQuality
from app.source_image_information import source_image_information

banner_information_policy = 1013


def banner_text_replacement(progress, entry, assessment):
    if not isinstance(assessment, dict) or (assessment.get("kind"), assessment.get("decision")) != ("BANNER", "RESTORE"):
        return False
    progress.verify()
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    cached = database.session.get(WebsiteImageQuality, (customer_id, entry["source_sha256"], banner_information_policy))
    if cached:
        if cached.assessment != {"text_replacement": False}:
            unavailable_source_image(progress, entry, "Banner-Einordnung besitzt keinen gültigen eigenen Originalnachweis")
        return False
    asset = SimpleNamespace(
        source_url=entry["source_url"],
        source_sha256=entry["source_sha256"],
        sha256=hashlib.sha256(entry["content"]).hexdigest(),
        content=entry["content"],
    )
    progress.save("SOURCE_IMAGE_INFO")
    try:
        information = source_image_information(progress, [asset], {entry["source_url"]}, {}, text_only=True)
    except MediaUnavailable as error:
        unavailable_source_image(progress, entry, str(error))
    if information:
        entry["source_information"] = information[entry["source_url"]]
    else:
        progress.verify(lock=True)
        database.session.add(
            WebsiteImageQuality(
                customer_id=customer_id,
                source_sha256=entry["source_sha256"],
                policy=banner_information_policy,
                assessment={"text_replacement": False},
            )
        )
        database.session.commit()
    progress.save("SOURCE_MEDIA_QUALITY")
    return entry.get("source_information", {}).get("kind") == "TEXT_GRAPHIC"
