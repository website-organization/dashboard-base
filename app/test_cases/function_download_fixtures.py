import hashlib

from app.source_function_downloads import source_function_downloads
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.test_cases.source_fixtures import source_page


def original_download_fixture():
    page = source_page('<a id="download" href="original.pdf" download="Original Anleitung.pdf">Anleitung</a>')
    source = {"pages": [page]}
    inventory = source_function_inventory(source)
    original = inventory["pages"][0]
    identifier = original["capabilities"][0]["id"]
    case = {
        "id": "own-download",
        "path": "index.html",
        "description": "Tatsächliche Originaldatei samt Dateinamen herunterladen",
        "steps": [
            {"kind": "visible", "selector": "#download", "value": "", "attribute": ""},
            {"kind": "download", "selector": "#download", "value": identifier, "attribute": ""},
            {"kind": "visible", "selector": "#download", "value": "", "attribute": ""},
        ],
    }
    plan = {
        "capabilities": [{"id": identifier, "status": "CASES_REQUIRED", "reason": "Originaldatei erhalten", "case_ids": [case["id"]]}],
        "cases": [case],
    }
    content = b"Own opaque download fixture"
    digest = hashlib.sha256(content).hexdigest()
    review = {
        "source": source,
        "source_downloads_policy": 2,
        "source_downloads_source_sha256": inventory_digest(source),
        "source_downloads": [
            {
                "kind": "FILE",
                "url": original["capabilities"][0]["source"]["attributes"]["href"],
                "path": "assets/original.pdf",
                "sha256": digest,
                "source_sha256": digest,
                "bytes": len(content),
                "filename": "Original Anleitung.pdf",
            }
        ],
    }
    contract = source_function_downloads(review, plan, original)[0]
    return review, inventory, plan, contract, content


def original_download_results(inventory, plan, contract, identifier, attested=False):
    case = plan["cases"][0]
    views = []
    for index, width in enumerate([1440, 390]):
        download = {key: contract[key] for key in ["id", "case_id", "contract_sha256", "sha256", "bytes", "filename"]}
        download["file"] = f"{identifier}-{width}-download-{index:03}.bin"
        if attested:
            download["comparison"] = {"policy": 1, "status": "PASSED"}
        views.append(
            {
                "width": width,
                "checks": dict.fromkeys(["navigation", "layout", "resources", "information"], "PASSED"),
                "cases": [{"id": case["id"], "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 1}],
                "downloads": [download],
            }
        )
    return {"source_sha256": inventory["source_sha256"], "plan_sha256": inventory_digest(plan), "views": views}
