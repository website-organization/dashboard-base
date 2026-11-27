from urllib.parse import urljoin

from app.source_image_recovery import declared_image_recoveries
from app.source_navigation_literal import original_document_base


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
