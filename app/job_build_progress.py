from collections import Counter

from app.build_steps import steps
from app.job_descriptions import failure_description
from app.media_process import MediaUnavailable
from app.source_catalog_contract import catalog_controls
from app.source_download_urls import source_download_urls
from app.source_function_review import source_function_review_error
from app.source_umap_capture import umap_controls


def download_total(source):
    try:
        return len(source_download_urls(source)) if source.get("pages") else None
    except (MediaUnavailable, KeyError, TypeError, ValueError):
        return None


def step_counts(review):
    source = review.get("source", {})
    pages = source.get("pages", [])
    library = review.get("media_library", [])
    catalog_total = sum(len(catalog_controls(page)) for page in pages)
    resources = review.get("original_resources", {})
    original_audit = review.get("original_audit", {})
    catalogue = review.get("original_catalogue", {})
    rebuild = review.get("rebuild_plan", {})
    failed_plans = rebuild.get("failed_attempts", {})
    plan_counts = Counter(entry["status"] for key, entry in rebuild.get("pages", {}).items() if key not in failed_plans)
    plan_counts["BLOCKED"] += len(failed_plans)
    maps = [value for page in pages for value in page.get("embedded_maps", [])]
    locations = sum(len(layer["data"]["features"]) for value in maps for layer in value["layers"])
    missing = len(resources.get("unavailable", []))
    viewer_docs = review.get("linked_model_documents", {}).get("documents", {})
    models = review.get("linked_model_assets", {}).get("resources", {})
    viewers = ""
    if viewer_docs:
        captured = sum("document_sha256" in entry for entry in viewer_docs.values())
        inspected = sum(entry.get("status") == "GLB_INSPECTED" for entry in models.values())
        viewers = f" · {captured} verlinkte 3D-Ansichten gesichert · {inspected} Modelldateien geometrisch geprüft"
        browser = review.get("linked_model_browser", {})
        if browser:
            results = browser.get("pages", {})
            observations = [row["model_responses"] for row in results.values()]
            passed = sum(len(views) == 2 and all(v["controls_confirmed"] and v["models_loaded"] for v in views) for views in observations)
            viewers += f" · {len(results)} Viewer im Browser geprüft, davon {passed} mit bestätigter Bedienung"
            if browser.get("current"):
                viewers += " · Aktuell: " + browser["address"]
    booklets = review.get("linked_booklets", {})
    if booklets:
        documents = booklets["documents"].values()
        pages_in_books = sum(document.get("pages", 0) for document in documents)
        reached = sum(row["status"] == "CAPTURED" for row in booklets["resources"].values())
        viewers += f" · Blätterbroschüren: {len(booklets['documents'])} Dokumente, {pages_in_books} konfigurierte Seiten, {reached} Dateien gesichert"
    panorama = review.get("panorama_quality", {})
    presentation = review.get("presentation_review", {}).get("current", {})
    current_visual = (
        f"; visuelle Prüfung: {presentation['path']} ({presentation['width']}px), {presentation['images']} Bildabschnitte" if presentation else ""
    )
    return {
        "original_pages": (len(pages), None, "Seiten erfasst"),
        "original_resources": (
            len(resources.get("responses", {})),
            len(resources.get("index", [])),
            f"Dateireferenzen abgeglichen; {missing} nicht erreichbar{viewers}",
        ),
        "original_images": (review.get("source_images_collected", 0), review.get("source_images_total"), "Originalbilder gesichert"),
        "original_variants": (len(review.get("source_image_variants", {}).get("records", {})), None, "Originalvarianten verglichen"),
        "original_verification": (
            len(original_audit.get("pages", {})),
            len(pages) if pages else None,
            "Originalseiten auf Desktop und Mobil gerendert",
        ),
        "original_positions": (catalogue.get("items", 0), None, f"Positionen mit {catalogue.get('references', 0)} Herkunftsstellen erfasst"),
        "rebuild_plan": (
            plan_counts["READY"],
            rebuild.get("total_scopes"),
            f"Nachbaupläne freigegeben · {plan_counts['PROPOSED']} zur unabhängigen Prüfung · "
            f"{plan_counts['BLOCKED']} ungeklärt · {len(rebuild.get('pending_dependencies', []))} abhängig von Teilplänen",
        ),
        "original_maps": (len(maps), sum(len(umap_controls(page)) for page in pages), f"Originalkarten mit {locations} Standortobjekten erfasst"),
        "original_information": (sum(bool(entry.get("source_information")) for entry in library), None, "Grafiken mit erfassten Informationen"),
        "media_quality": (len(library), None, "Bildvarianten vorbereitet"),
        "panorama_quality": (
            panorama.get("ready", 0),
            panorama.get("total", 0),
            f"Panoramaflächen scharf bestätigt; {panorama.get('reviewed', 0)} doppelt geprüft; {panorama.get('blocked', 0)} ungeklärt",
        ),
        "original_downloads": (len(review.get("source_downloads", [])), download_total(source), "Downloads gesichert"),
        "generation": (review.get("generation_next_page", 0), len(pages) if pages else None, "Quelldokumente umgesetzt"),
        "function_planning": (len(review.get("function_planning", {}).get("pages", {})), len(pages) if pages else None, "Seiten mit Prüfplan"),
        "browser_verification": (
            len(review.get("function_execution", {}).get("pages", {})),
            len(pages) if pages else None,
            "Seiten geprüft" + current_visual,
        ),
        **(
            {"original_functions": (sum(len(page.get("catalog_states", [])) for page in pages), catalog_total, "Produktzuordnungen gesichert")}
            if catalog_total
            else {}
        ),
    }


def job_build_progress(job, build):
    if build is None or build.update_request_id:
        return {"steps": [], "has_recorded_history": False}
    review = build.review or {}
    saved, counts = review.get("build_steps", {}), step_counts(review)
    proof = review.get("source_functions", {}).get("status") == "PASSED"
    verified = proof and source_function_review_error(build, review.get("validated_release")) is None
    result = []
    for key, label in steps:
        if key == "original_maps" and not counts["original_maps"][1]:
            continue
        if key == "panorama_quality" and not counts["panorama_quality"][1]:
            continue
        record = dict(saved.get(key, {}))
        status, reason = record.get("status", "PENDING"), None
        if key == review.get("source_review_step", "original_functions") and build.status == "SOURCE_REVIEW":
            status, reason = "BLOCKED", str(review.get("source_review") or "Originalfunktionen benötigen weitere Erfassung")[:2000]
        if status == "RUNNING" and job.last_error and job.status in {"FAILED", "PENDING"}:
            status, reason = "FAILED", failure_description(job.last_error)
        if key == "browser_verification" and verified:
            status = "PASSED"
        if key == "admin_review" and verified and job.status == "DONE":
            status = "PASSED"
        completed, total, count_label = counts.get(key, (None, None, None))
        result.append(
            {
                "id": key,
                "label": label,
                "status": status,
                "started_at": record.get("started_at"),
                "updated_at": record.get("updated_at"),
                "finished_at": record.get("finished_at"),
                "attempts": record.get("attempts", 0),
                "completed": completed,
                "total": total,
                "count_label": count_label,
                "reason": reason,
            }
        )
    return {"steps": result, "has_recorded_history": bool(saved)}
