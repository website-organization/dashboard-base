from app.panorama_rendered_quality import validate_panorama_media
from app.presentation_attestation import validate_presentation_records
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import source_function_inventory
from app.source_function_review import validate_source_function_review
from app.website_validation import SiteValidationError


def rendered_media_evidence(build, publication):
    review = build.review
    if review.get("source_presentation_policy") != 1:
        issue = {"path": "Website", "code": "media-quality-proof-missing", "message": "Desktop- und Mobilaufnahmen fehlen im Medienprüfplan"}
        raise SiteValidationError({"step": "media_quality", "issues": [issue]})
    proof = review.get("source_functions")
    validate_source_function_review(review, proof, build.id, publication)
    pages = source_function_inventory(planned_original_source(review))["pages"]
    images, targets = 0, 0
    for page in pages:
        views = proof["pages"][str(page["source_page"])]["views"]
        validate_presentation_records(build.id, review, page, views)
        images += validate_panorama_media(review, build.customer_id, page, views)
        targets += sum(len(view["presentation"]) for view in views)
    return {"viewports": [1440, 390], "presentation_targets": targets, "panorama_views": images, "source_sha256": proof["source_sha256"]}
