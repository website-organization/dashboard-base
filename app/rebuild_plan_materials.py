import hashlib

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.agent_files import website_path
from app.database import database
from app.image_quality_cache import image_quality_policy
from app.models import WebsiteAsset, WebsiteBuild, WebsiteImageQuality
from app.panorama_planning_evidence import panorama_planning_evidence
from app.prepared_text_cache import prepared_format_metadata, verify_prepared_text_files
from app.rebuild_form_materials import planning_form_materials, scope_form_materials
from app.rebuild_map_handlers import planning_map_handlers
from app.rebuild_material_scope import scope_component_materials, scope_planning_receipts, scope_prepared_files
from app.rebuild_model_frames import stored_model_frame_visuals
from app.rebuild_module_imports import resolved_prepared_imports
from app.rebuild_module_sources import prepared_module_sources, prepared_repository_layout
from app.rebuild_original_media import original_media_visual_metadata
from app.rebuild_panorama_bindings import validate_prepared_panorama_bindings
from app.rebuild_panorama_quality_index import panorama_quality_index
from app.rebuild_panorama_visuals import panorama_visual_metadata
from app.rebuild_plan_resources import rebuild_resource_texts
from app.rebuild_plan_visuals import rebuild_visual_metadata
from app.rebuild_prepared_visuals import prepared_visual_metadata
from app.resource_bitmap_visuals import original_resource_visual_metadata
from app.source_function_components import function_component_brief
from app.source_function_inventory import inventory_digest
from app.source_image_information import source_information_policy, source_information_ready
from app.source_image_variant_evidence import prepared_variant_evidence
from app.source_maps import original_maps


def rebuild_materials(progress, workspace, components, catalogue):
    review = progress.state
    verify_prepared_text_files(review, workspace)
    validate_prepared_panorama_bindings(review, workspace, catalogue)
    paths = {entry["path"] for key in ["panorama_bindings", "catalog_bindings", "map_bindings"] for entry in review.get(key, []) if "path" in entry}
    paths.update(entry["module"] for key in ["panorama_bindings", "catalog_bindings", "map_bindings"] for entry in review.get(key, []))
    for key in ["catalog_bindings", "map_bindings", "interaction_bindings"]:
        paths.update(path for entry in review.get(key, []) for path in entry["files"])
    paths.update(entry["path"] for entry in review.get("media_library", []))
    paths.update(entry["path"] for entry in review.get("source_downloads", []) if entry.get("kind") == "FILE")
    inventory = workspace.inventory()
    for entry in review.get("panorama_bindings", []):
        prefix = entry["module"].rsplit("/", 1)[0] + "/"
        paths.update(name for name in inventory if name.startswith(prefix) and name.endswith(".ts"))
    files = {}
    for name in sorted(paths):
        path = workspace.site / website_path(name, media=True)
        if path.is_symlink() or not path.is_file():
            raise ValueError("Nachbauplan benötigt die tatsächlich vorbereiteten unveränderten Medien- und Funktionsdateien")
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for entry in review.get("media_library", []):
        if files[entry["path"]] != entry["sha256"]:
            raise ValueError("Bilddatei des Nachbauplans wurde seit ihrer Vorbereitung verändert")
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    assets = select(WebsiteAsset.path, WebsiteAsset.source_sha256).where(WebsiteAsset.build_id == progress.build_id)
    source_hashes = dict(database.session.execute(assets).all())
    quality = database.session.scalars(
        select(WebsiteImageQuality)
        .where(WebsiteImageQuality.customer_id == customer_id, WebsiteImageQuality.policy == image_quality_policy)
        .options(defer(WebsiteImageQuality.content))
    ).all()
    assessments = {entry.source_sha256: entry.assessment for entry in quality}
    information = database.session.scalars(
        select(WebsiteImageQuality).where(WebsiteImageQuality.customer_id == customer_id, WebsiteImageQuality.policy == source_information_policy)
    ).all()
    readings = {entry.source_sha256: {"policy": entry.policy, "assessment": entry.assessment} for entry in information}
    panorama_quality = panorama_planning_evidence(customer_id, review)
    media = [
        {
            **entry,
            "original_quality_assessment": assessments.get(source_hashes.get(entry["path"])),
            "original_information_assessment": readings.get(source_hashes.get(entry["path"])),
            **({"original_variant_assessments": variants} if (variants := prepared_variant_evidence(review, entry)) else {}),
            **({"panorama_quality_assessment": panorama_quality[entry["url"]]} if entry["url"] in panorama_quality else {}),
        }
        for entry in review.get("media_library", [])
    ]
    return {
        "policy": 1,
        "files": files,
        "repository_layout": prepared_repository_layout(workspace),
        "module_sources": prepared_module_sources(workspace, files),
        **({"prepared_text_formatting": formatting} if (formatting := prepared_format_metadata(review, files)) else {}),
        "components_sha256": inventory_digest(components),
        "components": function_component_brief(components, complete_library_limit=65536),
        "media": media,
        "prepared_visuals": [
            *prepared_visual_metadata(media, inventory, source_hashes),
            *original_resource_visual_metadata(progress.build_id, review, catalogue, media),
            *panorama_visual_metadata(media, review["source"], inventory, source_hashes, lambda path: (workspace.site / path).read_bytes()),
            *original_media_visual_metadata(review, catalogue, media, inventory, source_hashes, lambda path: (workspace.site / path).read_bytes()),
        ],
        "media_information_ready": source_information_ready(review),
        "panoramas": review.get("panorama_bindings", []),
        "catalogs": review.get("catalog_bindings", []),
        "location_collections": review.get("map_bindings", []),
        "interactions": review.get("interaction_bindings", []),
        "downloads": review.get("source_downloads", []),
        **(planning_form_materials(review) | stored_model_frame_visuals(progress.build_id, review)),
        **planning_map_handlers(progress.build_id, review["source"], catalogue),
        "original_views": rebuild_visual_metadata(review, progress.build_id),
        "original_resource_texts": rebuild_resource_texts(review, progress.build_id, catalogue),
    }


def scope_rebuild_materials(materials, original, page_index, history=None):
    selected = {key: value for key, value in materials.items() if key != "model_frame_visuals"}
    scope_planning_receipts(selected, page_index)
    selected["original_views"] = materials["original_views"].get(str(page_index), [])
    selected["original_resource_texts"] = [
        entry for entry in materials["original_resource_texts"] if page_index is None or page_index in entry["pages"]
    ]
    for field in ["panoramas", "catalogs", "location_collections", "interactions"]:
        selected[field] = [entry for entry in materials.get(field, []) if entry["source_page"] == page_index]
    scope_form_materials(selected, original, page_index)
    if page_index is not None:
        scope_prepared_files(materials, original, selected)
        paths = {entry["path"] for entry in selected["media"]}
        selected["prepared_visuals"] = [
            entry
            for entry in materials.get("prepared_visuals", [])
            if (
                entry.get("kind") in {"PANORAMA_OVERVIEW", "ORIGINAL_BITMAP_OVERVIEW", "ORIGINAL_RESOURCE_BITMAP_OVERVIEW", "MAP_STYLE_OVERVIEW"}
                and entry["page_index"] == page_index
            )
            or entry.get("path") in paths
        ]
        selected["module_sources"] = [entry for entry in materials.get("module_sources", []) if entry["path"] in selected.get("files", {})]
        scope_component_materials(materials, original, selected, page_index, history)
    else:
        selected.update(media=[], prepared_visuals=[], module_sources=[])
    selected["resolved_relative_imports"] = resolved_prepared_imports(selected)
    selected["panorama_face_quality_index"] = panorama_quality_index(selected)
    methods = selected["available_methods"] = ["STATIC_NATIVE"]
    if selected["panoramas"]:
        methods.append("SHARED_PANORAMA")
    if selected["location_collections"]:
        methods.append("SHARED_LOCATION_COLLECTION")
    if selected["catalogs"]:
        methods.append("SHARED_CATALOG")
    methods.extend("SHARED_" + kind for kind in ["NAVIGATION", "SLIDESHOW"] if any(entry["kind"] == kind for entry in selected["interactions"]))
    if selected["form_backend"]:
        methods.append("OWN_FORM_BACKEND")
    if original and original_maps(original):
        methods.append("APPROVED_OSM_LOCATION")
        selected["map_replacements"] = original_maps(original)
    return selected
