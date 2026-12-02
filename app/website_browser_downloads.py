import hashlib
import http.client
from copy import deepcopy
from pathlib import PurePosixPath
from urllib.parse import urldefrag

from app.agent_files import website_path
from app.download_filename import valid_download_filename
from app.function_download_filename import binary_download_filename
from app.source_download_urls import source_download_control
from app.source_function_inventory import inventory_digest
from app.website_limits import maximum_website_file_bytes


def browser_download_materials(context, target, workspace):
    capture = context["results"].get("0", {}).get("data", {})
    implementation = context["results"].get("2", {}).get("data", {})
    records = {entry["url"]: entry for entry in implementation.get("source_downloads", implementation.get("state", {}).get("source_downloads", []))}
    selected = {function["id"] for function in target["plan"]["functions"]}
    downloads = {}
    for function in capture.get("functions", []):
        original = function.get("source", {})
        if function["id"] not in selected or not source_download_control(original):
            continue
        address = urldefrag(original["attributes"]["href"])[0]
        record = records.get(address)
        if not record or record.get("kind") not in {"FILE", "HTML_PAGE"}:
            raise ValueError("Downloadfunktion benötigt ihre aktuelle vorbereitete Originaldatei: " + function["id"])
        path = website_path(record["path"], media=True)
        if path not in workspace.inventory():
            raise ValueError("Downloadfunktion verweist auf keine aktuelle eigene Datei: " + path)
        if record["kind"] == "FILE":
            content = (workspace.site / path).read_bytes()
            page = capture["source"]["pages"][function["source_page"]]
            filename = binary_download_filename(record, original, page["url"])
            if hashlib.sha256(content).hexdigest() != record["sha256"] or record.get("source_sha256") != record["sha256"]:
                raise ValueError("Vorbereitete Download-Datei entspricht nicht dem erfassten Original: " + path)
        else:
            content = rendered_download(workspace, path)
            filename = record.get("filename") or original.get("attributes", {}).get("download")
            if not isinstance(filename, str) or PurePosixPath(filename).suffix.lower() not in {"", ".html", ".htm"}:
                raise ValueError("HTML-Download benötigt seinen erfassten HTML-Dateinamen")
            if not PurePosixPath(filename).suffix:
                filename += ".html"
        if not valid_download_filename(filename) or not 0 < len(content) <= maximum_website_file_bytes:
            raise ValueError("Download benötigt seinen vollständigen zulässigen Dateinamen und Inhalt")
        downloads[function["id"]] = {
            "id": function["id"],
            "source_url": address,
            "path": path,
            "filename": filename,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
    return downloads


def rendered_download(workspace, path):
    from app.website_project_preview import live_project_endpoint

    port = live_project_endpoint(workspace.slug)
    if port is None:
        raise ValueError("HTML-Download benötigt die tatsächliche laufende Vorschau")
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        connection.request("GET", "/" + path)
        response = connection.getresponse()
        content = response.read(maximum_website_file_bytes + 1)
        if response.status != 200 or not response.getheader("Content-Type", "").startswith("text/html"):
            raise ValueError("HTML-Download ist in der aktuellen Vorschau nicht abrufbar")
        return content
    finally:
        connection.close()


def bind_browser_downloads(program, available):
    contracts, covered = [], set()
    for case in program["cases"]:
        own = set()
        for step in case["steps"]:
            if step["kind"] != "download":
                continue
            identifier = step["value"]
            if identifier not in available or identifier in own:
                raise ValueError("Browser-Download benötigt genau eine aktuelle Originalfunktion je Fall")
            own.add(identifier)
            covered.add(identifier)
            contract = {**deepcopy(available[identifier]), "case_id": case["id"]}
            contracts.append({**contract, "contract_sha256": inventory_digest(contract)})
    if covered != set(available):
        raise ValueError("Alle zugeordneten Originaldownloads benötigen eine tatsächliche Datei- und Dateinamenprüfung")
    program["downloads"] = contracts
    return program
