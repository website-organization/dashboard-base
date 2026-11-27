import json
import os
import re
import stat

from app.artifact_archive import stream_digest
from app.database import database
from app.models import WebsiteBuild
from app.preview_requirements import required_artifact_checks
from app.release_downloads import prepare_download_evidence
from app.runner_commands import run_command
from app.source_function_release import ensure_function_release_plan
from app.website_publication import PublicationUnavailable


def release_files(root):
    if root.is_symlink() or not root.is_dir():
        raise PublicationUnavailable("Geprüftes Vorschau-Artefakt fehlt")
    records, size = {}, 0
    for count, path in enumerate(root.rglob("*"), 1):
        if count > 10000:
            raise PublicationUnavailable("Vorschau-Artefakt überschreitet die Dateigrenzen")
        metadata = path.lstat()
        if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022:
            raise PublicationUnavailable("Vorschau-Artefakt benötigt geschützte eigene Dateien")
        if stat.S_ISREG(metadata.st_mode):
            size += metadata.st_size
            if size > 256 * 1024 * 1024:
                raise PublicationUnavailable("Vorschau-Artefakt überschreitet die Dateigrenzen")
            with path.open("rb") as source:
                records[str(path.relative_to(root))] = stream_digest(source)
        elif not stat.S_ISDIR(metadata.st_mode):
            raise PublicationUnavailable("Vorschau-Artefakt enthält einen unzulässigen Dateityp")
    if "index.html" not in records or not (root / "index.html").stat().st_size:
        raise PublicationUnavailable("Geprüftes Vorschau-Artefakt benötigt eine Einstiegsseite")
    return records


def prepare_checked_release(progress, repository, commit):
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise PublicationUnavailable("Konkreter Vorschau-Commit erforderlich")
    progress.verify()
    build = database.session.get(WebsiteBuild, progress.build_id)
    checks = progress.state.get("checks", {})
    if build is None or any(checks.get(name) != "PASSED" for name in required_artifact_checks(build) - {"selective_build"}):
        raise PublicationUnavailable("Vorschau-Build benötigt alle vorbereitenden Prüfungen")
    if repository.git("rev-parse", "HEAD") != commit or repository.git("status", "--porcelain", "--", f"all_websites/{repository.slug}"):
        raise PublicationUnavailable("Vorschau-Artefakt benötigt den unveränderten Commit-Stand")
    ensure_function_release_plan(progress, repository)
    root = repository.root / "dist" / repository.slug
    cached = repository.validated_release
    if cached and cached["identity"]["commit"] == commit:
        expected = cached["identity"]
        if release_files(root) != cached["files"]:
            raise PublicationUnavailable("Das geprüfte Vorschau-Artefakt wurde nach dem Build verändert")
    else:
        repository.prepare()
        sequence = run_command(["just", "release-sequence", commit], repository.root, repository.environment).strip()
        if not re.fullmatch(r"[1-9][0-9]{0,11}", sequence):
            raise PublicationUnavailable("Gemeinsame Veröffentlichungsfolge ist ungültig")
        expected = {
            "version": 1,
            "slug": repository.slug,
            "commit": commit,
            "sequence": int(sequence),
            "source_tree": repository.git("rev-parse", f"{commit}:all_websites/{repository.slug}"),
        }
        environment = {**repository.environment, "SITE_RELEASE_COMMIT": commit, "SITE_RELEASE_SEQUENCE": sequence}
        progress.save("BUILDING")
        repository.check_command("build", ["just", "build-site", repository.slug], environment)
        artifact = root / ".website-release.json"
        if artifact.is_symlink() or not artifact.is_file() or artifact.stat().st_size > 4096 or json.loads(artifact.read_text()) != expected:
            raise PublicationUnavailable("Versionierter Vorschau-Build gehört nicht zum geprüften Commit")
        repository.validated_release = {"identity": expected, "files": release_files(root)}
    repository.check_scope()
    from app.artifact_dependencies import artifact_dependencies

    progress.save("ARTIFACT_DEPENDENCIES", artifact_dependencies=artifact_dependencies(repository))
    if "pipeline" in progress.state and not progress.state.get("recovery"):
        progress.save("ARTIFACT_READY", validated_artifact=repository.validated_release)
    downloads = prepare_download_evidence(progress, repository, expected)
    if (
        checks.get("selective_build") != "PASSED"
        or progress.state.get("validated_release") != expected
        or (downloads["files"] and progress.state.get("validated_downloads") != downloads)
    ):
        progress.save("VALIDATED", checks={**checks, "selective_build": "PASSED"}, validated_release=expected, validated_downloads=downloads)
    if "pipeline" in progress.state:
        progress.save("ARTIFACT_READY", validated_artifact=repository.validated_release)
    return expected
