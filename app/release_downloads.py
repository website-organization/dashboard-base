import hashlib
import stat

from app.agent_files import website_path
from app.document_download_information import check_document_download_information
from app.pipeline_check_collection import collect_check, require_no_findings
from app.website_publication import PublicationUnavailable


def release_download_files(review, repository, findings=None):
    documents = [entry for entry in review.get("source_downloads", []) if entry.get("kind") == "HTML_PAGE"]
    if not documents:
        return {}
    planned = review.get("function_planning", {}).get("download_files", {})
    root = repository.root / "dist" / repository.slug
    manifest = repository.validated_release["files"]
    result = {}
    for entry in documents:
        try:
            path = website_path(entry["path"])
            expected = planned.get(path)
            if not path.endswith(".html") or not isinstance(expected, dict) or set(expected) != {"sha256", "bytes"}:
                raise PublicationUnavailable("HTML-Export benötigt seine unabhängig geplante eigene Quelldatei")
            original = repository.site / path
            if original.is_symlink() or not original.is_file() or original.stat().st_size != expected["bytes"]:
                raise PublicationUnavailable("HTML-Export-Quelldatei wurde nach der unabhängigen Planung verändert")
            with original.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected["sha256"]:
                    raise PublicationUnavailable("HTML-Export-Quellinhalt wurde nach der unabhängigen Planung verändert")
            target = root / path
            metadata = target.lstat()
            if not stat.S_ISREG(metadata.st_mode) or path not in manifest or not 0 < metadata.st_size <= 20 * 1024 * 1024:
                raise PublicationUnavailable("Gebauter HTML-Export besitzt keine begrenzte freigegebene Artefaktdatei")
            result[path] = {"sha256": manifest[path], "bytes": metadata.st_size}
        except (ValueError, KeyError, TypeError, OSError, PublicationUnavailable) as error:
            if findings is None:
                raise
            findings.append({"path": entry["path"], "code": "download-artifact-unavailable", "message": str(error)[:4000]})

    return result


def check_built_downloads(progress, repository):
    findings = []
    files = release_download_files(progress.state, repository, findings)
    identity = repository.validated_release["identity"]
    progress.save("DOWNLOAD_ARTIFACTS", validated_downloads={"identity": identity, "files": files})
    root = repository.root / "dist" / repository.slug
    for entry in progress.state.get("source_downloads", []):
        if entry.get("kind") != "HTML_PAGE" or entry["path"] not in files:
            continue
        collect_check(
            "download_information",
            entry["path"],
            lambda entry=entry: check_document_download_information(
                progress.state,
                entry["url"],
                entry["path"],
                (root / entry["path"]).read_bytes(),
                repository.validated_release["files"],
            ),
            findings,
        )
    require_no_findings("built_downloads", findings)
    return files


def prepare_download_evidence(progress, repository, expected):
    if progress.state.get("recovery"):
        return {"identity": expected, "files": {}}
    if "pipeline" not in progress.state:
        return {"identity": expected, "files": release_download_files(progress.state, repository)}
    from app.acceptance_static import run_static_check
    from app.agent_workspace import agent_workspace

    with agent_workspace(repository.slug, repository.site) as workspace:
        run_static_check(progress, workspace, repository, "built_downloads", lambda: check_built_downloads(progress, repository))
    return progress.state.get("validated_downloads", {"identity": expected, "files": {}})
