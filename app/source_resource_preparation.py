from datetime import UTC, datetime
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from sqlalchemy import select

from app.agent_media import source_media_urls
from app.database import database
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest
from app.source_resource_inventory import original_resource_index
from app.source_resource_process import collect_public_resources
from app.source_resource_storage import store_original_resource_batch


def captured_original_resources(build_id, source_sha256, urls):
    fields = [
        WebsiteSourceResource.url,
        WebsiteSourceResource.final_url,
        WebsiteSourceResource.sha256,
        WebsiteSourceResource.size,
        WebsiteSourceResource.content_type,
    ]
    rows = database.session.execute(
        select(*fields).where(
            WebsiteSourceResource.build_id == build_id,
            WebsiteSourceResource.source_sha256 == source_sha256,
            WebsiteSourceResource.url.in_(urls),
        )
    ).all()
    result = {}
    for url, final, digest, size, kind in rows:
        entry = {
            "url": url,
            "status": "CAPTURED",
            "final_url": final,
            "sha256": digest,
            "bytes": size,
            "content_type": kind,
            "content_disposition": None,
            "provenance": "DOCUMENT_ARCHIVE",
        }
        if url in result and result[url] != entry:
            raise ValueError("Originaldatei besitzt mehrere widersprüchliche Inhalte im aktuellen Quellbestand")
        result[url] = entry
    return result


def prepare_source_resources(progress, directory, update=False):
    source = progress.state["source"]
    digest = inventory_digest(source)
    if not update and progress.state.get("original_snapshot", {}).get("source_sha256") != digest:
        raise ValueError("Originaldateisicherung benötigt den aktuellen gesicherten Originalbestand")
    additional = [url for url in progress.state.get("update_source", {}).get("request_urls", []) if url.startswith(("https://", "http://"))]
    requested = sorted(source_media_urls({"pages": [], "request_urls": additional}))
    index = original_resource_index(source, progress.state.get("original_dependencies", []), requested)
    if update:
        index = [entry for entry in index if urlsplit(entry["url"]).hostname != "website.invalid"]
    urls = {entry["url"] for entry in index}
    prior = progress.state.get("original_resources", {})
    compatible = prior.get("policy") == 1 and type(prior.get("policy")) is int and prior.get("source_sha256") == digest
    resume_stage = prior.get("resume_stage") if compatible and not prior.get("coverage_complete") else progress.state.get("stage", "PENDING")
    resume_stage = resume_stage or progress.state.get("stage", "PENDING")
    responses = {url: entry for url, entry in prior.get("responses", {}).items() if url in urls} if compatible else {}
    known = captured_original_resources(progress.build_id, digest, urls)
    for url, entry in known.items():
        if url not in responses or responses[url].get("sha256") != entry["sha256"]:
            responses[url] = entry
    if any(entry.get("status") == "CAPTURED" and url not in known for url, entry in responses.items()):
        raise ValueError("Bereits gesicherte Originaldatei fehlt im aktuellen persistenten Quellbestand")
    state = {
        "policy": 1,
        "source_sha256": digest,
        "index": index,
        "responses": responses,
        "coverage_complete": False,
        "original_inventory_approved": False,
        "resume_stage": prior.get("resume_stage", resume_stage) if compatible else resume_stage,
    }
    pending = sorted(
        url for url in urls if responses.get(url, {}).get("status") != "CAPTURED" and responses.get(url, {}).get("http_status") not in {404, 410}
    )
    if pending:
        progress.save("SOURCE_RESOURCES", original_resources=state)
    for start in range(0, len(pending), 16):
        progress.verify()
        with TemporaryDirectory(prefix="original-files-", dir=directory) as archive:
            result = collect_public_resources(pending[start : start + 16], archive)
            successful = {entry["url"]: entry for entry in result if entry["status"] == "CAPTURED"}
            progress.verify(lock=True)
            if successful:
                store_original_resource_batch(progress.build_id, digest, archive, successful)
            now = datetime.now(UTC).isoformat()
            for entry in result:
                previous = responses.get(entry["url"], {})
                if {key: value for key, value in previous.items() if key != "checked_at"} != entry:
                    responses[entry["url"]] = {**entry, "checked_at": now}
            progress.save("SOURCE_RESOURCES", original_resources={**state, "responses": dict(responses)})
    complete = {
        **state,
        "responses": responses,
        "coverage_complete": set(responses) == urls,
        "unavailable": [entry["id"] for entry in index if responses[entry["url"]]["status"] == "UNAVAILABLE"],
    }
    if not complete["coverage_complete"]:
        raise ValueError("Mindestens eine Originaldatei wurde weder gesichert noch als konkreter Befund erfasst")
    if prior != complete:
        progress.save("SOURCE_FILES_READY", original_resources=complete)
        if resume_stage not in {"PENDING", "SOURCE_READY", "SOURCE_INDEX_READY", "SOURCE_RESOURCES", "SOURCE_FILES_READY"}:
            progress.save(resume_stage)
    return complete
