from sqlalchemy import select
import hashlib

from app.agent_files import AgentFileError, website_path, website_text
from app.database import database
from app.models import WebsiteSourceResource
from app.prepared_text_cache import prepare_canonical_text
from app.source_catalog_bindings import catalog_binding_files
from app.source_catalog_display import load_catalog_display_positions
from app.source_function_inventory import inventory_digest
from app.website_limits import maximum_website_bytes, maximum_website_files


def catalog_original_responses(progress):
    return read_catalog_originals(progress.state, progress.build_id)


def read_catalog_originals(review, build_id):
    from app.update_baseline import baseline_evidence_build

    if previous := baseline_evidence_build(review, build_id):
        return read_catalog_originals(previous.review, previous.id)
    states = [state for page in review["source"]["pages"] for state in page.get("catalog_states", [])]
    if not states:
        return {}
    digest = inventory_digest(review["source"])
    if review.get("original_snapshot", {}).get("source_sha256") != digest:
        raise AgentFileError("Katalogvorbereitung benötigt den aktuellen gesicherten Originalbestand")
    expected = {(state["url"], state["response_sha256"]) for state in states}
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == build_id,
            WebsiteSourceResource.source_sha256 == digest,
            WebsiteSourceResource.sha256.in_({state["response_sha256"] for state in states}),
        )
    ).all()
    result, covered = {}, set()
    for row in rows:
        if (row.url, row.sha256) not in expected or row.url != row.final_url:
            continue
        if len(row.content) != row.size or hashlib.sha256(row.content).hexdigest() != row.sha256:
            raise AgentFileError("Gesicherte Original-Produktantwort fehlt oder wurde verändert")
        value = {"content": row.content, "content_type": row.content_type}
        if row.sha256 in result and result[row.sha256] != value:
            raise AgentFileError("Gesicherte Original-Produktantwort besitzt widersprüchliche Herkunftsdaten")
        result[row.sha256] = value
        covered.add((row.url, row.sha256))
    if covered != expected:
        raise AgentFileError("Mindestens eine aktuelle Original-Produktantwort fehlt in der Sicherung")
    return result


def write_catalog_modules(workspace, files, bindings):
    current = workspace.inventory()
    for entry in [entry for binding in bindings for entry in binding["media"]]:
        path = website_path(entry["path"], media=True)
        if path not in current:
            raise AgentFileError("Funktionsmodul benötigt sein vorhandenes vorbereitetes Originalbild")
        with (workspace.site / path).open("rb") as content:
            if hashlib.file_digest(content, "sha256").hexdigest() != entry["sha256"]:
                raise AgentFileError("Funktionsmodul benötigt sein unverändertes vorbereitetes Originalbild")
    replacements = {website_path(name): website_text(content) for name, content in files.items()}
    prospective = {**current, **{name: len(content) for name, content in replacements.items()}}
    if len(prospective) > maximum_website_files or sum(prospective.values()) > maximum_website_bytes:
        raise AgentFileError("Vorbereitete Funktionsmodule überschreiten die Website-Grenzen")
    if any(parent.as_posix() in prospective for name in replacements for parent in (workspace.site / name).relative_to(workspace.site).parents):
        raise AgentFileError("Vorbereitete Funktionsmodule widersprechen vorhandenen Dateipfaden")
    if any((workspace.site / name).is_dir() for name in replacements):
        raise AgentFileError("Vorbereitetes Funktionsmodul darf kein Verzeichnis ersetzen")
    for name, content in replacements.items():
        if name in current and (workspace.site / name).read_bytes() == content:
            continue
        target = workspace.site / name
        target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        target.write_bytes(content)
        target.chmod(0o600)


def prepare_catalog_bindings(progress, workspace, repository=None, catalogue=None):
    originals = catalog_original_responses(progress)
    if not originals:
        return
    progress.verify()
    positions = load_catalog_display_positions(progress.state, progress.build_id, catalogue)
    files, bindings = catalog_binding_files(progress.state["source"], originals, progress.state.get("media_library", []), positions)
    files = prepare_canonical_text(progress, workspace, files, repository)
    write_catalog_modules(workspace, files, bindings)
    if progress.state.get("catalog_bindings") != bindings:
        progress.save(progress.state["stage"], catalog_bindings=bindings)
