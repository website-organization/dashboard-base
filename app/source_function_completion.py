from app.database import database
from app.function_attestations import collect_function_attestations
from app.function_catalog_protocol import requested_function_catalogs
from app.function_collection_protocol import requested_function_collections
from app.function_download_protocol import requested_function_downloads
from app.function_form_protocol import requested_function_forms
from app.function_partial_reuse import merge_reused_views
from app.function_result_protocol import validate_function_results
from app.function_tour_protocol import requested_function_tours
from app.models import WebsiteBuild
from app.presentation_context import presentation_paths
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.source_function_tours import source_function_tours
from app.website_validation import SiteValidationError


def complete_function_receipt(proof, current, build_id, plan, inventory, page, checked_at):
    result = {name: proof[name] for name in ["source_sha256", "plan_sha256", "views"]}
    requested_tours, requested_downloads = requested_function_tours(plan, page), requested_function_downloads(plan, page)
    requested_forms = requested_function_forms(plan, page)
    requested_catalogs = requested_function_catalogs(plan, page)
    requested_collections = requested_function_collections(plan, page)
    build = database.session.get(WebsiteBuild, build_id)
    review = build.review
    findings = collect_function_attestations(proof, current, build, plan, page, checked_at)
    merge_reused_views(proof, current, build)
    tours = source_function_tours(review, plan, page) if requested_tours else []
    downloads = source_function_downloads(review, plan, page) if requested_downloads else []
    forms = source_function_forms(review, plan, page) if requested_forms else []
    catalogs = source_function_catalogs(review, plan, page, build_id) if requested_catalogs else []
    collections = source_function_collections(review, plan, page) if requested_collections else []
    checked = validate_function_results(
        result,
        plan,
        inventory,
        page,
        tours=tours,
        require_image_comparison=False,
        downloads=downloads,
        require_download_comparison=False,
        forms=forms,
        require_form_comparison=False,
        catalogs=catalogs,
        collections=collections,
        presentation_paths=presentation_paths(review, page),
        require_presentation_review=False,
    )
    if checked["status"] != "PASSED":
        findings.append({"path": page["path"], "code": "browser-incomplete", "message": str(checked)[:4000]})
    if findings:
        raise SiteValidationError({"step": "browser", "issues": findings})
    if tours or downloads or forms or presentation_paths(review, page) is not None:
        validate_function_results(
            result,
            plan,
            inventory,
            page,
            tours=tours,
            downloads=downloads,
            forms=forms,
            catalogs=catalogs,
            collections=collections,
            presentation_paths=presentation_paths(review, page),
        )
    return result
