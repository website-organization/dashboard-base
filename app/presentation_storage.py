import hashlib

from sqlalchemy import func, select

from app.build_artifact_records import save_artifact_record
from app.database import database
from app.models import WebsitePresentationView
from app.source_function_inventory import inventory_digest


def store_presentation_image(build, context, tile, content):
    if hashlib.sha256(content).hexdigest() != tile["image"]["sha256"] or len(content) != tile["image"]["bytes"]:
        raise ValueError("Darstellungsbild wurde vor seiner Speicherung verändert")
    identity = {
        "source_sha256": context["source_sha256"],
        "publication": context["publication"],
        "source_page": context["source_page"],
        "width": context["width"],
        "path": context["target"]["path"],
        "top": tile["top"],
        "image": tile["image"],
    }
    digest = inventory_digest(identity)
    row = database.session.scalar(
        select(WebsitePresentationView).where(WebsitePresentationView.build_id == build.id, WebsitePresentationView.capture_sha256 == digest)
    )
    if row:
        if row.proof != identity or row.screenshot != content or row.screenshot_sha256 != tile["image"]["sha256"]:
            raise ValueError("Gesicherter Darstellungsbeleg wurde nach seiner Aufnahme verändert")
    else:
        total = database.session.scalar(
            select(func.coalesce(func.sum(func.octet_length(WebsitePresentationView.screenshot)), 0)).where(
                WebsitePresentationView.build_id == build.id
            )
        )
        if total + len(content) > 512 * 1024 * 1024:
            raise ValueError("Darstellungsbilder überschreiten gemeinsam die Auftragsgrenze")
        database.session.add(
            WebsitePresentationView(
                build_id=build.id, capture_sha256=digest, screenshot_sha256=tile["image"]["sha256"], proof=identity, screenshot=content
            )
        )
    save_artifact_record("presentations", build.id, capture_sha256=digest, proof=identity, screenshot=content)
    database.session.commit()
    return digest
