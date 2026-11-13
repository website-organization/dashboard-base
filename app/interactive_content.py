import hashlib
import re

from sqlalchemy import select

from app.database import database
from app.interactive_definition import interactive_control, interactive_slug
from app.models import PortalRequest, PortalUpload, WebsiteBuild


def interactive_content_checks(case, run, version, operation):
    control = interactive_control(run.report)
    if case.slug != interactive_slug or not control or control["mode"] != "AUTOMATIC" or operation not in {"review", "live"}:
        return None
    selected = int(version.split(":")[0])
    records = database.session.execute(
        select(PortalRequest, WebsiteBuild)
        .join(WebsiteBuild, WebsiteBuild.update_request_id == PortalRequest.update_request_id)
        .where(PortalRequest.customer_id == case.customer_id, WebsiteBuild.customer_id == case.customer_id, WebsiteBuild.id <= selected)
        .where(WebsiteBuild.status == "PUSHED")
        .order_by(WebsiteBuild.id)
    )
    texts, images = [], []
    for request, _ in records:
        admin = re.search(r"Interaktive Adminänderung [123] " + re.escape(run.id[:6]) + r"\.", request.prompt)
        if admin:
            texts.append(admin.group())
        quoted = re.findall("„([^“]+)“", request.prompt)
        if not quoted or not quoted[0].startswith("Mock-Update 03 " + run.id[:6] + " "):
            continue
        uploads = list(database.session.scalars(select(PortalUpload).where(PortalUpload.request_id == request.id)))
        if len(quoted) != 3 or len(uploads) != 1:
            raise ValueError("Eindeutiger eigener automatischer Promptauftrag mit einem Testbild erforderlich")
        upload = uploads[0]
        if upload.content_type != "image/png" or hashlib.sha256(upload.content).hexdigest() != upload.sha256:
            raise ValueError("Das eigene automatische Testbild wurde verändert")
        texts.extend([quoted[0], quoted[2]])
        images.append({"alt": quoted[1], "sha256": upload.sha256})
    texts = list(dict.fromkeys(texts))
    if len(texts) > 7 or len(images) > 3:
        raise ValueError("Die automatischen Änderungen überschreiten den eigenen Testumfang")
    return {"texts": texts, "images": images} if texts or images else None
