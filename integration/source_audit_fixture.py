import hashlib
import json
import os
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image

from app.build_progress import BuildProgress
from app.database import database
from app.models import Target, WebsiteBuild
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_function_inventory import inventory_digest
from app.source_resource_inventory import original_resource_index
from app.source_resource_preparation import captured_original_resources
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page
from integration.fixtures import approved_customer


def original_audit_fixture(case):
    customer = approved_customer(1)
    build = database.session.query(WebsiteBuild).one()
    url = "https://original.example.invalid/"
    database.session.get(Target, customer.target_id).url = url
    html = b'<html lang="de"><head><title>Original</title></head><body><p>Originalinhalt</p><a href="/detail.html">Details</a></body></html>'
    page = {**source_page(html.decode(), url), "aliases": [], "document_sha256": hashlib.sha256(html).hexdigest()}
    source = {"source_url": url, "pages": [page]}
    archive = case.directory / "initial"
    archive.mkdir(mode=0o700)
    configure_source_capture(archive)
    capture_source_response(url, url, "text/html", html)
    snapshot = store_source_snapshot(build.id, source, archive)
    build.review = None
    database.session.commit()
    progress = BuildProgress({"build_id": build.id})
    progress.save(
        "SOURCE_FILES_READY",
        source=source,
        original_snapshot=snapshot,
        original_resources={
            "source_sha256": inventory_digest(source),
            "coverage_complete": True,
            "index": original_resource_index(source),
            "responses": captured_original_resources(build.id, inventory_digest(source), [url]),
        },
    )
    requests, responses = case.directory / "requests", case.directory / "responses"
    for directory in [requests, responses]:
        directory.mkdir(mode=0o770)
    case.application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
    return build, progress, requests, responses


def original_audit_proof(progress, responses):
    audit, page = progress.state["original_audit"], progress.state["source"]["pages"][0]
    current = audit["current"]
    views = []
    for sequence, width in enumerate([1440, 390]):
        image = BytesIO()
        Image.new("RGB", (width, 1000), "white").save(image, format="JPEG")
        content = image.getvalue()
        filename = f"{current['id']}-{width}-{sequence:03}.jpg"
        (responses / filename).write_bytes(content)
        (responses / filename).chmod(0o640)
        views.append(
            {
                "width": width,
                "document": {
                    "title": page["title"],
                    "language": page["language"],
                    "texts": page["text"],
                    "links": [{"url": entry["url"], "text": entry["text"]} for entry in page["links"]],
                    "media": [],
                    "controls": [],
                    "frames": [],
                },
                "requests": [
                    {"url": page["url"], "method": "GET", "resource_type": "document", "status": "ARCHIVED", "sha256": page["document_sha256"]}
                ],
                "interactions": {
                    "policy": 1,
                    "complete": True,
                    "states": [],
                    "pending": 0,
                    "limitations": ["READ_ONLY_ACTIONS"],
                    "continuation": [],
                    "observed": [],
                    "queued": [],
                    "omitted": 0,
                    "previous_sha256": None,
                },
                "errors": [],
                "screenshot": {"file": filename, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)},
            }
        )
    return {
        "id": current["id"],
        "build_id": progress.build_id,
        "page_index": 0,
        "source_sha256": audit["source_sha256"],
        "manifest_sha256": audit["archive"]["sha256"],
        "document_sha256": page["document_sha256"],
        "checked_at": datetime.now(UTC).isoformat(),
        "status": "CAPTURED",
        "views": views,
        "error": None,
        "diagnostic": None,
    }


def publish_original_audit_proof(progress, responses, proof):
    path = responses / (progress.state["original_audit"]["current"]["id"] + ".json")
    path.write_text(json.dumps(proof))
    path.chmod(0o640)
