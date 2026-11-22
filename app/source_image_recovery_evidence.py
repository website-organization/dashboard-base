from urllib.parse import urljoin

from sqlalchemy import select

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.source_image_recovery import collect_source_image, declared_image_recoveries
from app.source_navigation_literal import original_document_base


def recover_cached_image_evidence(progress):
    state = progress.state
    saved = dict(state.get("source_image_recoveries", {}))
    responses = state.get("original_resources", {}).get("responses", {})
    for url, declared in declared_image_recoveries(state["source"]).items():
        response = responses.get(url, {})
        if url in saved or response.get("http_status") not in {404, 410}:
            continue
        asset = database.session.scalar(
            select(WebsiteAsset).where(
                WebsiteAsset.build_id == progress.build_id,
                WebsiteAsset.source_url == url,
                WebsiteAsset.path.like("assets/original-%"),
                ~WebsiteAsset.path.like("%-sharp.%"),
            )
        )
        if not asset:
            continue
        progress.verify()
        _, result = collect_source_image((url, False, declared))
        metadata, content = result or ({}, b"")
        recovery = metadata.get("source_recovery")
        if not recovery or asset.sha256 != recovery["sha256"] or asset.content != content:
            raise MediaUnavailable("Gespeichertes CMS-Bild lässt sich nicht an die Originaldeklaration binden: " + url)
        saved[url] = recovery
        progress.save(state["stage"], source_image_recoveries=dict(saved))


def include_image_recovery_evidence(context, review, page):
    if not page or not (recoveries := review.get("source_image_recoveries")):
        return
    prepared = {entry["url"]: entry for entry in context["prepared_materials"].get("media", [])}
    if not (prepared.keys() & recoveries.keys()):
        return
    evidence = {}
    declarations = declared_image_recoveries({"pages": [page]})
    base = original_document_base(page)
    for position, element in enumerate(page.get("interactive_elements", [])):
        attributes = element.get("attributes", {})
        if element.get("tag") != "img" or not attributes.get("src"):
            continue
        url = urljoin(base, attributes["src"])
        receipt, asset = recoveries.get(url), prepared.get(url)
        if not receipt or not asset or receipt.get("kind") != "DECLARED_CMS_IMAGE" or receipt.get("original_url") != url:
            continue
        if declarations.get(url, {}).get("url") != receipt.get("url"):
            continue
        if (attributes.get("data-nxs-id"), attributes.get("data-nxs-s")) != (receipt["asset_id"], receipt["variant"]):
            continue
        if receipt["sha256"] != asset["sha256"] or receipt["original_status"] not in {404, 410}:
            continue
        entry = evidence.setdefault(url, {"original_http_status": receipt["original_status"], "source": receipt["url"], "sha256": receipt["sha256"]})
        entry.setdefault("element_positions", []).append(position)
        entry["prepared_path"] = asset["path"]
    if evidence:
        context["verified_image_recoveries"] = evidence
