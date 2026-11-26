import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteBuild, WebsiteOriginalView
from app.original_catalogue_items import OriginalCatalogue
from app.rebuild_plan_execution import current_rebuild_contexts
from app.source_function_forms import function_form_identity
from app.source_function_inventory import inventory_digest
from app.test_cases.source_fixtures import source_page
from integration.fixtures import approved_customer
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review


def dependency_fixture(case, children):
    approved_customer(1)
    build = database.session.query(WebsiteBuild).one()
    pages = []
    for index, embedded in enumerate(children):
        url = f"https://original.example.invalid/page-{index}.html"
        links = '<a href="page-0.html">Home</a><a href="page-1.html">Details</a>'
        frames = "".join(f'<iframe src="page-{child}.html" title="Teilseite {child}"></iframe>' for child in embedded)
        html = f'<html lang="de"><head><title>Seite {index}</title></head><body><p>Inhalt {index}</p>{links}{frames}</body></html>'
        pages.append({**source_page(html, url), "aliases": [], "document_sha256": inventory_digest(html)})
    source = {"source_url": pages[0]["url"], "pages": pages}
    review = {"source": source, "original_audit": {"policy": 2, "complete": True}}
    builder = OriginalCatalogue()
    builder.source_inventory(source)
    for index, page in enumerate(pages):
        builder.source_page(page, index)
    catalogue = {
        **builder.result(),
        "source_sha256": inventory_digest(source),
        "audit_sha256": inventory_digest(review["original_audit"]),
        "limitations": [],
    }
    materials = {
        "original_views": {},
        "original_resource_texts": [],
        "media": [],
        "components": [],
        "files": {},
        "form_backend": function_form_identity(review),
    }
    for index in range(len(pages)):
        materials["original_views"][str(index)] = []
        for width in [1440, 390]:
            buffer = BytesIO()
            Image.new("RGB", (width, 100), "white").save(buffer, format="PNG")
            content = buffer.getvalue()
            digest = hashlib.sha256(content).hexdigest()
            materials["original_views"][str(index)].append({"width": width, "sha256": digest, "bytes": len(content)})
            database.session.add(
                WebsiteOriginalView(
                    build_id=build.id,
                    source_sha256=inventory_digest(source),
                    page_index=index,
                    width=width,
                    proof={"view": {"screenshot": {"sha256": digest, "bytes": len(content)}, "errors": []}},
                    screenshot=content,
                    screenshot_sha256=digest,
                )
            )
    build.review = None
    database.session.commit()
    progress = BuildProgress({"build_id": build.id})
    progress.save("SOURCE_DOM_READY", **review)
    for target in ["app.rebuild_plan_execution.load_original_catalogue", "app.rebuild_plan_validation.load_original_catalogue"]:
        mocked = patch(target, return_value=catalogue)
        mocked.start()
        case.addCleanup(mocked.stop)
    mocked = patch("app.rebuild_plan_execution.original_planning_materials", return_value=materials)
    mocked.start()
    case.addCleanup(mocked.stop)
    return build, progress, current_rebuild_contexts(review, catalogue, materials)


def dependency_proposal(context, images=()):
    proposal = rebuild_proposal(context, images)
    for capability in proposal["capabilities"]:
        capability["method"] = "LOCAL_FRAME_WITH_OWN_VERIFIED_PAGE"
    return proposal


def dependency_review(context, plan, images):
    return rebuild_review()
