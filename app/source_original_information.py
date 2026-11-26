import hashlib
from types import SimpleNamespace

from sqlalchemy import select

from app.agent_errors import CodexExecutionError
from app.database import database
from app.image_information_protocol import image_information_result
from app.media_process import MediaUnavailable
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest
from app.source_image_information import informative_original_urls, source_image_information, source_information_policy


def original_information_resources(progress):
    urls = informative_original_urls(progress.state["source"])
    digest = inventory_digest(progress.state["source"])
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == progress.build_id,
            WebsiteSourceResource.source_sha256 == digest,
            WebsiteSourceResource.url.in_(urls),
        )
    )
    result = {}
    for row in rows:
        if hashlib.sha256(row.content).hexdigest() != row.sha256 or len(row.content) != row.size:
            raise MediaUnavailable("Original-Informationsgrafik wurde seit ihrer Sicherung verändert")
        if row.url in result and result[row.url].sha256 != row.sha256:
            raise MediaUnavailable("Original-Informationsgrafik besitzt widersprüchliche gesicherte Antworten")
        result[row.url] = row
    if set(result) != urls:
        raise MediaUnavailable("Original-Informationsgrafik fehlt im gesicherten Bestand")
    return result


def valid_original_information(facts, digest):
    if not isinstance(facts, dict) or facts.get("source_sha256") != digest:
        return False
    try:
        checked = image_information_result({"images": {digest: {key: facts.get(key) for key in ("kind", "texts", "uncertain")}}}, [digest])
    except CodexExecutionError:
        return False
    return checked[digest]["uncertain"] is False


def prepare_original_information(progress):
    resources = original_information_resources(progress)
    source_sha256 = inventory_digest(progress.state["source"])
    saved = progress.state.get("original_image_information", {})
    images = saved.get("images", {}) if saved.get("policy") == source_information_policy and saved.get("source_sha256") == source_sha256 else {}
    known = {entry["url"]: entry.get("source_information") for entry in progress.state.get("media_library", [])}
    if progress.state.get("source_information_policy") != source_information_policy:
        known = {}
    retained, pending = {}, []
    for url, row in resources.items():
        facts = images.get(url) or known.get(url)
        if valid_original_information(facts, row.sha256):
            retained[url] = facts
        else:
            pending.append(SimpleNamespace(source_url=url, source_sha256=row.sha256, sha256=row.sha256, content=row.content))
    if pending:
        progress.save("SOURCE_IMAGE_INFO")
        retained.update(source_image_information(progress, pending, set(resources), {}))
    value = {"policy": source_information_policy, "source_sha256": source_sha256, "images": retained}
    if value != saved:
        progress.save("ORIGINAL_INFO_READY", original_image_information=value)
    return value


def original_information_materials(progress):
    saved = progress.state.get("original_image_information", {})
    if saved.get("policy") != source_information_policy or saved.get("source_sha256") != inventory_digest(progress.state["source"]):
        return []
    resources = original_information_resources(progress)
    return [
        {"url": url, "sha256": row.sha256, "original_information_assessment": saved["images"][url]}
        for url, row in resources.items()
        if valid_original_information(saved.get("images", {}).get(url), row.sha256)
    ]
