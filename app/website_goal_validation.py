import hashlib
import json
import shutil
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from app.agent_files import AgentFileError
from app.runner_commands import RunnerCommandError, command_environment, run_command
from app.validation_capacity import validation_slot
from app.website_project_files import project_configuration
from app.website_project_imports import project_import_references


def dependency_identity(site, entry):
    pending = [entry, *[name for name in project_configuration if (site / name).is_file()]]
    if (site / "src/main.tsx").is_file():
        pending.append("src/main.tsx")
    pending.extend(path.relative_to(site).as_posix() for path in (site / "src").rglob("*.d.ts"))
    pending.extend(path.relative_to(site).as_posix() for path in (site / "scripts").rglob("*") if path.is_file())
    known = {}
    while pending:
        name = pending.pop()
        if name in known:
            continue
        path = site / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Prüfstand benötigt eine vorhandene eigene Datei: " + name)
        content = path.read_bytes()
        known[name] = hashlib.sha256(content).hexdigest()
        if path.suffix not in {".ts", ".tsx", ".css"}:
            continue
        for reference in project_import_references(Path(name), content):
            if not reference.startswith("."):
                continue
            base = path.parent / reference.split("?", 1)[0].split("#", 1)[0]
            candidates = [base, *[Path(str(base) + suffix) for suffix in (".ts", ".tsx", ".json", ".css")], base / "index.ts", base / "index.tsx"]
            selected = next((candidate for candidate in candidates if candidate.is_file()), None)
            if selected:
                pending.append(selected.resolve().relative_to(site.resolve()).as_posix())
    return hashlib.sha256(json.dumps(known, sort_keys=True).encode()).hexdigest()


@contextmanager
def validation_snapshot(access):
    with TemporaryDirectory(prefix="goal-validation-", dir=access.workspace.root) as directory:
        target = Path(directory) / "website"
        with access.mutation_lock:
            identity = dependency_identity(access.workspace.site, access.entry)
            shutil.copytree(access.workspace.site, target, ignore=shutil.ignore_patterns("node_modules", ".git", "dist", ".vite"))
            modules = access.workspace.site / "node_modules"
            if modules.exists():
                (target / "node_modules").symlink_to(modules.resolve(), target_is_directory=True)
        yield target, identity


def validate_goal(access):
    observe = getattr(access, "validation_observer", lambda values: None)
    started = monotonic()
    record = {"status": "WAITING", "started_at": datetime.now(UTC).isoformat()}
    observe({"validation_check": dict(record)})
    with validation_slot():
        record.update(status="RUNNING", admitted_at=datetime.now(UTC).isoformat(), wait_seconds=round(monotonic() - started, 3))
        observe({"validation_check": dict(record)})
        try:
            result = validate_reserved_goal(access)
        except BaseException as error:
            record.update(status="FAILED", error=str(error))
            raise
        else:
            record.update(status="PASSED")
            return result
        finally:
            record.update(finished_at=datetime.now(UTC).isoformat(), seconds=round(monotonic() - started, 3))
            observe({"validation_check": dict(record)})


def validate_reserved_goal(access):
    access.validation = None
    with validation_snapshot(access) as (site, identity):
        try:
            output = run_command(["just", "goal-check", access.entry], site, command_environment(site), 300)
        except RunnerCommandError as error:
            raise AgentFileError(error.diagnostics or str(error), access.page["path"]) from None
        with access.mutation_lock:
            if dependency_identity(access.workspace.site, access.entry) != identity:
                raise ValueError("Geprüfte Seitendateien wurden während der Validierung verändert; aktuellen Stand erneut prüfen")
            access.validation = {"entry": access.entry, "sha256": access.digest(access.entry), "dependencies_sha256": identity, "output": output}
            return {"status": "PASSED", **access.validation}
