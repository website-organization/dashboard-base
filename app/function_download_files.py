import hashlib
import re
from pathlib import PurePosixPath

from app.agent_files import maximum_file_text_bytes, website_path, website_text
from app.document_download_information import check_document_download_information
from app.download_filename import valid_download_filename
from app.rebuild_source_projection import planned_original_source
from app.source_document_downloads import prepared_document_download
from app.source_routes import page_routes
from app.website_validation import SiteValidationError


def function_download_files(review, workspace):
    documents = [entry for entry in review.get("source_downloads", []) if entry.get("kind") == "HTML_PAGE"]
    if not documents:
        return {}
    routes = page_routes(planned_original_source(review))
    names, result, issues = workspace.inventory(), {}, []
    for entry in documents:
        try:
            if not prepared_document_download(entry, entry["url"], routes):
                raise ValueError("HTML-Export benötigt seine aktuellen ursprünglichen Antwort-Metadaten")
            path = website_path(entry["path"])
            if not path.endswith(".html") or path not in names:
                raise ValueError("HTML-Export benötigt seine vollständig erstellte eigene Seite")
            content = (workspace.site / path).read_bytes()
            website_text(content.decode("utf-8"))
            if not content:
                raise ValueError("HTML-Export darf kein leeres eigenes Dokument enthalten")
            check_document_download_information(review, entry["url"], path, content)
            result[path] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
        except (ValueError, KeyError, TypeError, OSError) as error:
            issues.append({"path": entry.get("path", "Website"), "code": "download-information-invalid", "message": str(error)[:4000]})
    if issues:
        raise SiteValidationError({"step": "download_information", "issues": issues})
    return result


def describe_download_files(review, workspace):
    result = {}
    for entry in review.get("source_downloads", []):
        if entry.get("kind") != "HTML_PAGE":
            continue
        path = workspace.site / website_path(entry["path"])
        if path.is_file() and not path.is_symlink():
            content = path.read_bytes()
            result[entry["path"]] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
    return result


def html_download_details(review, entry, original):
    routes = page_routes(planned_original_source(review))
    if entry.get("url") not in routes or not prepared_document_download(entry, entry["url"], routes):
        raise ValueError("HTML-Export besitzt keine aktuellen eindeutigen Original-Metadaten")
    planned = review.get("function_planning", {}).get("download_files", {}).get(entry["path"])
    release = review.get("validated_release")
    exports = review.get("validated_downloads", {})
    if review.get("contract_planning"):
        exports = {"files": {entry["path"]: planned}}
    elif (
        not isinstance(release, dict)
        or set(release) != {"version", "slug", "commit", "sequence", "source_tree"}
        or type(release["version"]) is not int
        or release["version"] != 1
        or not isinstance(release["commit"], str)
        or not re.fullmatch(r"[a-f0-9]{40}", release["commit"])
        or not isinstance(release["source_tree"], str)
        or not re.fullmatch(r"[a-f0-9]{40}", release["source_tree"])
        or type(release["sequence"]) is not int
        or release["sequence"] < 1
        or release.get("source_tree") != review.get("source_tree")
        or not isinstance(exports, dict)
        or set(exports) != {"identity", "files"}
        or exports.get("identity") != release
        or not isinstance(planned, dict)
        or set(planned) != {"sha256", "bytes"}
        or not isinstance(planned["sha256"], str)
        or not re.fullmatch(r"[a-f0-9]{64}", planned["sha256"])
        or type(planned["bytes"]) is not int
        or not 0 < planned["bytes"] <= maximum_file_text_bytes
    ):
        raise ValueError("HTML-Export benötigt seine aktuelle geprüfte und veröffentlichte Artefaktversion")
    content = exports["files"].get(entry["path"]) if isinstance(exports["files"], dict) else None
    if (
        not isinstance(content, dict)
        or set(content) != {"sha256", "bytes"}
        or not isinstance(content["sha256"], str)
        or not re.fullmatch(r"[a-f0-9]{64}", content["sha256"])
        or type(content["bytes"]) is not int
        or not 0 < content["bytes"] <= 20 * 1024 * 1024
    ):
        raise ValueError("HTML-Export benötigt einen gebundenen Dateinachweis des neu erstellten eigenen Dokuments")
    filename = entry["filename"] or original.get("attributes", {}).get("download")
    if not isinstance(filename, str) or not valid_download_filename(filename) or filename != filename.strip():
        raise ValueError("HTML-Export besitzt keine eindeutig belegte ursprüngliche Dateinamen-Semantik")
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in {"", ".html", ".htm"}:
        raise ValueError("HTML-Export benötigt einen gesonderten Nachweis seines ursprünglichen Dateityps")
    filename += ".html" if not extension else ""
    if not valid_download_filename(filename):
        raise ValueError("HTML-Export überschreitet die Dateinamen-Grenze")
    return {**content, "filename": filename}
