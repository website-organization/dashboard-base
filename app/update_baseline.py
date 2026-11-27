import hashlib
from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.models import WebsiteAsset, WebsiteBuild
from app.source_function_inventory import inventory_digest
from app.update_resource_baseline import inherit_resource_baseline

baseline_fields = (
    "media_plan",
    "media_library",
    "source_downloads",
    "source_downloads_policy",
    "source_downloads_source_sha256",
    "source_information_policy",
    "original_image_information",
    "form_backend_id",
    "form_backend_source_build",
    "catalog_bindings",
    "map_bindings",
    "interaction_bindings",
    "umap_backups",
    "panorama_loading_localizations",
    "panorama_static_information",
    "panorama_bindings",
    "rebuild_plan",
    "original_snapshot",
    "original_resources",
    "source_image_unavailable",
    "original_catalogue",
    "original_audit",
    "source_image_recoveries",
    "missing_source_images",
)


def inherit_update_baseline(progress, repository, workspace, current):
    if progress.state.get("update_source"):
        previous = baseline_evidence_build(progress.state, progress.build_id)
        if previous is not None:
            inherit_resource_baseline(progress, previous)
        return
    tree = repository.git("rev-parse", f"HEAD:all_websites/{repository.slug}")
    build = database.session.get(WebsiteBuild, progress.build_id)
    previous = database.session.scalar(
        select(WebsiteBuild)
        .where(
            WebsiteBuild.customer_id == build.customer_id,
            WebsiteBuild.id != build.id,
            WebsiteBuild.status == "PUSHED",
            WebsiteBuild.review["source_tree"].astext == tree,
        )
        .order_by(WebsiteBuild.id.desc())
        .limit(1)
    )
    if previous is None or not (previous.review or {}).get("source", {}).get("pages"):
        progress.save("UPDATE_BASELINE", update_source=current)
        return
    inherit_resource_baseline(progress, previous)
    review = previous.review
    fields = {key: deepcopy(review[key]) for key in baseline_fields if key in review}
    assets = database.session.scalars(select(WebsiteAsset).where(WebsiteAsset.build_id == previous.id)).all()
    files = workspace.files()
    existing = set(database.session.scalars(select(WebsiteAsset.path).where(WebsiteAsset.build_id == build.id)))
    for asset in assets:
        content = files.get(asset.path)
        if content is None or hashlib.sha256(content).hexdigest() != asset.sha256 or asset.path in existing:
            continue
        values = {key: getattr(asset, key) for key in ("path", "source_url", "content_type", "source_sha256", "sha256")}
        database.session.add(WebsiteAsset(build_id=build.id, content=content, **values))
    fields["media_plan"] = [entry for entry in fields.get("media_plan", []) if entry["path"] in files]
    fields["media_library"] = [entry for entry in fields.get("media_library", []) if entry["path"] in files]
    baseline = {"build_id": previous.id, "source_tree": tree, "source_sha256": inventory_digest(review["source"])}
    progress.save(
        "UPDATE_BASELINE",
        source=deepcopy(review["source"]),
        update_source=current,
        update_baseline=baseline,
        function_planning_previous=deepcopy(review.get("function_planning", {}).get("pages", {})),
        **fields,
    )


def baseline_evidence_build(review, build_id):
    baseline = review.get("update_baseline")
    if not baseline:
        return None
    current = database.session.get(WebsiteBuild, build_id)
    previous = database.session.get(WebsiteBuild, baseline["build_id"])
    if (
        previous is None
        or current is None
        or previous.customer_id != current.customer_id
        or previous.id == current.id
        or previous.review.get("source_tree") != baseline["source_tree"]
        or inventory_digest(previous.review["source"]) != baseline["source_sha256"]
        or inventory_digest(review["source"]) != baseline["source_sha256"]
    ):
        raise ValueError("Update-Nachweise gehören nicht mehr zum unveränderten eigenen Ausgangsstand")
    return previous
