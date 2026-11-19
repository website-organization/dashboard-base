import hashlib

from app.function_download_files import function_download_files
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.test_cases.source_fixtures import source_page, viewport


def html_download_fixture(workspace):
    url = "https://own-source.example.invalid/document"
    original = '<a id="download" href="' + url + '" download="true">Originaldokument</a>'
    content = "<h1>Originalinformation</h1>"
    source = {"pages": [source_page(original), source_page(content, url)]}
    inventory = source_function_inventory(source)
    identifier = inventory["pages"][0]["capabilities"][0]["id"]
    case = {
        "id": "html-download",
        "path": "index.html",
        "description": "Neu erstelltes eigenes HTML mit ursprünglichem Dateinamen herunterladen",
        "steps": [
            {"kind": "visible", "selector": "#download", "value": "", "attribute": ""},
            {"kind": "download", "selector": "#download", "value": identifier, "attribute": ""},
            {"kind": "visible", "selector": "#download", "value": "", "attribute": ""},
        ],
    }
    plan = {
        "capabilities": [{"id": identifier, "status": "CASES_REQUIRED", "reason": "Originaldokument erhalten", "case_ids": [case["id"]]}],
        "cases": [case],
    }
    path = "pages/page-2.html"
    index = '<!doctype html><html lang="de"><head>' + viewport + '</head><body><a id="download" href="' + path
    index += '" download="true">Originaldokument</a></body></html>'
    document = '<!doctype html><html lang="de"><head>' + viewport + '\n<link rel="stylesheet" href="../style.css">\n'
    document += '<script type="module" src="../main.ts"></script></head><body>' + content + "</body></html>"
    files = {
        "index.html": index,
        path: document,
        "style.css": "body { font: 20px sans-serif; padding: 20px; }",
        "main.ts": "document.title += ' – Neu';",
    }
    workspace.apply({"files": [{"path": name, "content": value.replace("><", ">\n<")} for name, value in files.items()], "delete": []})
    review = {
        "source": source,
        "source_downloads_policy": 2,
        "source_downloads_source_sha256": inventory_digest(source),
        "source_downloads": [
            {
                "kind": "HTML_PAGE",
                "html_policy": 1,
                "url": url,
                "path": path,
                "final_url": url,
                "content_type": "text/html",
                "source_sha256": hashlib.sha256(content.encode()).hexdigest(),
                "bytes": len(content.encode()),
                "filename": None,
            }
        ],
    }
    review["function_planning"] = {"download_files": function_download_files(review, workspace)}
    return review, inventory, plan


def bind_html_download_release(review, files, slug="own-html-download"):
    identity = {"version": 1, "slug": slug, "commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
    review.update(source_tree=identity["source_tree"], validated_release=identity, validated_downloads={"identity": identity, "files": files})
