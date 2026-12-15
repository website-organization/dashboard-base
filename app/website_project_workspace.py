import hashlib
from pathlib import Path

from app.admin_change_identity import website_code_directory
from app.agent_files import AgentFileError, change_set, media_extensions
from app.agent_workspace import AgentWorkspace
from app.build_artifact_files import write_artifact_file
from app.source_text_constants import rendered_source_files
from app.website_limits import maximum_website_bytes, maximum_website_file_bytes, maximum_website_files, website_budget_bytes, website_inventory_bytes
from app.website_project_files import project_configuration, project_content_files, validate_project_imports
from app.website_project_results import project_phase_directory


class WebsiteProjectWorkspace(AgentWorkspace):
    independent = True

    def __init__(self, directory, slug):
        self.directory = Path(directory)
        self.slug = slug
        self.site = website_code_directory(self.directory) if self.directory.parent.name == "admin_aenderungen" else self.directory / "website-code"
        if self.site.resolve() != self.site:
            raise AgentFileError("Website-Code benötigt seinen eigenen unverknüpften Arbeitsordner")
        self.site.mkdir(mode=0o700, exist_ok=True)
        self.select_phase(1, 0)

    def select_phase(self, number, phase):
        self.root = project_phase_directory(self.directory, number, phase) / "eingabe"
        self.root.mkdir(mode=0o700, exist_ok=True)

    def inventory(self):
        result, total = {}, 0
        for path in project_content_files(self.site):
            size = path.stat().st_size
            total += website_budget_bytes(path.relative_to(self.site).as_posix(), size)
            if size > maximum_website_file_bytes or total > maximum_website_bytes or len(result) >= maximum_website_files:
                raise AgentFileError("Website-Code überschreitet seine Dateigrenzen")
            result[path.relative_to(self.site).as_posix()] = size
        return result

    def apply(self, response, *, original_texts=False):
        replacements, deleted = change_set(response)
        existing = self.inventory()
        if not original_texts:
            replacements = {
                name: content
                for name, content in replacements.items()
                if not (name.startswith("source-texts/") and name in existing and (self.site / name).read_bytes() == content)
            }
        if any(name in project_configuration or name.startswith("scripts/") for name in set(replacements) | set(deleted)):
            raise AgentFileError("Website-Änderungen dürfen keine Prüfskripte oder Projektkonfigurationen verändern")
        protected = next((name for name in set(replacements) | set(deleted) if name.startswith("source-texts/")), None)
        if not original_texts and protected:
            raise AgentFileError("Originaltextkonstanten werden ausschließlich aus den aktuellen Erfassungsdaten bereitgestellt", protected)
        prospective = {name: size for name, size in existing.items() if name not in deleted}
        prospective.update({name: len(content) for name, content in replacements.items()})
        if len(prospective) > maximum_website_files or website_inventory_bytes(prospective) > maximum_website_bytes:
            raise AgentFileError("Website-Code überschreitet seine Dateigrenzen")
        names = set(prospective)
        if any(parent.as_posix() in names for name in names for parent in Path(name).parents if parent != Path(".")):
            raise AgentFileError("Website-Dateien und Verzeichnisse widersprechen sich")
        if any((self.site / name).is_dir() for name in replacements):
            raise AgentFileError("Website-Code darf kein vorhandenes Verzeichnis ersetzen")
        validate_project_imports(self.site, replacements, deleted)
        if not original_texts:
            texts = {name: content for name, content in self.files(text_only=True).items() if name not in deleted}
            rendered_source_files({**texts, **replacements})
        for name in deleted:
            (self.site / name).unlink(missing_ok=True)
        for name, content in replacements.items():
            target = self.site / name
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            write_artifact_file(target, content)
        return self.snapshot()

    def snapshot(self):
        result = []
        for name, size in self.inventory().items():
            path = self.site / name
            content = path.read_bytes()
            entry = {"path": name, "sha256": hashlib.sha256(content).hexdigest()}
            if path.suffix.lower() in media_extensions:
                entry["bytes"] = size
            else:
                try:
                    entry["content"] = content.decode("utf-8")
                except UnicodeError:
                    raise AgentFileError("Website-Text ist nicht UTF-8", name) from None
            result.append(entry)
        return result
