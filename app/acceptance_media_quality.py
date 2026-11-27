from app.panorama_rendered_quality import validate_panorama_media
from app.presentation_attestation import validate_presentation_records
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import source_function_inventory
from app.website_validation import SiteValidationError


def rendered_media_evidence(build, publication):
    review = build.review
    if build.update_request_id:
        execution = review.get("function_execution", {})
        pages = execution.get("pages", {})
        if execution.get("failures") or not pages:
            raise ValueError("Darstellungs- und Medienprüfungen des Updates sind noch nicht vollständig bestanden")
        return {"viewports": [1440, 390], "pages": len(pages), "publication": publication}
    if review.get("source_presentation_policy") != 1:
        issue = {"path": "Website", "code": "media-quality-proof-missing", "message": "Desktop- und Mobilaufnahmen fehlen im Medienprüfplan"}
        raise SiteValidationError({"step": "media_quality", "issues": [issue]})
    proof = review.get("source_functions")
    pages = source_function_inventory(planned_original_source(review))["pages"]
    images, targets, issues = 0, 0, []
    execution = review.get("function_execution", {})
    proofs = {**execution.get("partial_pages", {}), **execution.get("pages", {}), **(proof or {}).get("pages", {})}
    for page in pages:
        try:
            views = proofs[str(page["source_page"])]["views"]
            validate_presentation_records(build.id, review, page, views)
            images += validate_panorama_media(review, build.customer_id, page, views)
            targets += sum(len(view["presentation"]) for view in views)
        except SiteValidationError as error:
            issues.extend(error.feedback.get("issues", []))
        except (ValueError, KeyError, TypeError, OSError) as error:
            issues.append({"path": page["path"], "code": "media-quality-proof-missing", "message": str(error)[:4000]})
    if issues:
        raise SiteValidationError({"step": "media_quality", "issues": issues})
    return {
        "viewports": [1440, 390],
        "presentation_targets": targets,
        "panorama_views": images,
        "source_sha256": execution.get("identity", {}).get("source_sha256", (proof or {}).get("source_sha256")),
    }
