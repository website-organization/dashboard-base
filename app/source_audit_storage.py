from sqlalchemy import func, select

from app.database import database
from app.models import WebsiteOriginalView
from app.source_audit_reconciliation import reconcile_original_view
from app.source_catalog_contract import catalog_controls
from app.source_catalog_observations import catalog_observation_policy
from app.source_function_inventory import inventory_digest
from app.source_interaction_observations import interaction_observation_policy
from app.source_interaction_resume import merged_interaction_observation
from app.source_lightbox_observations import lightbox_observation_policy, original_lightbox_controls
from app.source_panorama_observations import panorama_observation_policy
from app.source_slider_observations import requires_slider_observation, slider_observation_policy


def original_audit_rows(build_id, digest, index):
    return database.session.scalars(
        select(WebsiteOriginalView)
        .where(
            WebsiteOriginalView.build_id == build_id,
            WebsiteOriginalView.source_sha256 == digest,
            WebsiteOriginalView.page_index == index,
        )
        .order_by(WebsiteOriginalView.width.desc())
    ).all()


def stored_original_audit(build_id, digest, index, summary):
    rows = original_audit_rows(build_id, digest, index)
    if [row.width for row in rows] != [1440, 390]:
        raise ValueError("Gesicherte Desktop- oder Mobilansicht der Originalseite fehlt")
    if any(row.proof.get("audit_id") != summary.get("capture_id") for row in rows):
        raise ValueError("Gesicherte Originalansichten gehören zu unterschiedlichen Browseraufträgen")
    if inventory_digest([row.proof for row in rows]) != summary.get("evidence_sha256"):
        raise ValueError("Gesicherter Originalbrowser-Nachweis wurde nach seiner Erfassung verändert")
    if any(row.screenshot_sha256 != row.proof["view"]["screenshot"]["sha256"] for row in rows):
        raise ValueError("Gesicherte Originalansicht besitzt keinen passenden Bildnachweis")


def store_original_audit(build_id, digest, index, current, page, views, resources_sha256=None):
    existing = {row.width: row for row in original_audit_rows(build_id, digest, index)}
    findings, proofs = [], []
    for view, image in views:
        findings.extend({**entry, "width": view["width"]} for entry in reconcile_original_view(page, view))
        prior = existing.get(view["width"])
        if view.get("interactions") is not None:
            previous = prior.proof["view"].get("interactions") if prior else None
            view["interactions"] = {
                **merged_interaction_observation(previous, view["interactions"], view["requests"]),
                "resources_sha256": resources_sha256,
            }
        proof = {"audit_id": current["id"], "document_sha256": page["document_sha256"], "view": view}
        row = existing.get(view["width"])
        if row is None:
            row = WebsiteOriginalView(build_id=build_id, source_sha256=digest, page_index=index, width=view["width"])
            database.session.add(row)
        row.proof, row.screenshot, row.screenshot_sha256 = proof, image, view["screenshot"]["sha256"]
        proofs.append(proof)
    database.session.flush()
    stored = database.session.scalar(
        select(func.coalesce(func.sum(func.octet_length(WebsiteOriginalView.screenshot)), 0)).where(WebsiteOriginalView.build_id == build_id)
    )
    if stored > 512 * 1024 * 1024:
        raise ValueError("Gesicherte Originalansichten überschreiten gemeinsam ihre Auftragsgrenze")
    return {
        "capture_id": current["id"],
        "build_id": build_id,
        "evidence_sha256": inventory_digest(proofs),
        "findings": findings,
        "widths": [1440, 390],
        "interaction_policy": interaction_observation_policy,
        "interaction_complete": all(view.get("interactions", {}).get("complete") is True for view, _ in views),
        **({"panorama_policy": panorama_observation_policy} if page.get("panoramas") else {}),
        **({"slider_policy": slider_observation_policy} if requires_slider_observation(page) or any("slider" in view for view, _ in views) else {}),
        **({"lightbox_policy": lightbox_observation_policy} if original_lightbox_controls(page) else {}),
        **({"catalog_policy": catalog_observation_policy} if catalog_controls(page) else {}),
    }
