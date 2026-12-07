import hashlib
import json
import time

from app.agent_files import AgentFileError, website_path, website_text
from app.job_process import check_process_job
from app.runner_commands import RunnerCommandError, command_environment, run_command
from app.source_text_constants import constant_files
from app.source_text_formatting import format_project_files, format_project_texts
from app.source_text_modules import original_text_module
from app.technical_cleanup_access import TechnicalWebsiteAccess


class WebsiteGoalAccess(TechnicalWebsiteAccess):
    def __init__(self, workspace, source, page, claims, owner, mutation_lock, stopped):
        self.workspace, self.source, self.page = workspace, source, page
        self.claims, self.owner, self.mutation_lock, self.stopped = claims, owner, mutation_lock, stopped
        self.protected, self.pages = set(), {page["path"]}
        self.scope = None
        self.revisions, self.written, self.validation = {}, set(), None
        self.entry = "src/pages/" + page["id"] + "/main.tsx"
        self.inputs = {}

    def writable(self, name):
        private_page = name.startswith("src/pages/") and not name.startswith("src/pages/" + self.page["id"] + "/")
        return super().writable(name) and not private_page and not name.endswith(".html")

    def digest(self, name):
        path = self.workspace.site / name
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

    def call(self, name, arguments):
        check_process_job()
        if self.stopped.is_set():
            raise ValueError("Website-Goal wurde unterbrochen")
        self.claims.renew(self.owner)
        if name == "read_implementation_input":
            value = json.dumps(self.inputs[arguments["name"]], ensure_ascii=False)
            offset, limit = arguments["offset"], arguments["limit"]
            if type(offset) is not int or type(limit) is not int or offset < 0 or not 1 <= limit <= 32768:
                raise ValueError("Eingabedaten benötigen einen gültigen Lesebereich")
            return {"characters": len(value), "offset": offset, "content": value[offset : offset + limit]}
        if name == "wait_for_files":
            paths = [website_path(path, media=getattr(self.claims, "media", False)) for path in arguments["paths"]]
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                check_process_job()
                if self.stopped.is_set() or all((self.workspace.site / path).is_file() for path in paths):
                    break
                self.stopped.wait(0.2)
            return {"ready": [path for path in paths if (self.workspace.site / path).is_file()]}
        with self.mutation_lock:
            if name == "claim_files":
                paths = arguments["paths"]
                if any(not self.writable(path) for path in paths):
                    raise ValueError("Nur eigene Seite und bearbeitbare Projektdateien dürfen reserviert werden")
                result = self.claims.claim(self.owner, paths)
                self.revisions.update({path: self.digest(path) for path in result["claimed"]})
                return result
            if name == "release_files":
                return self.claims.release(self.owner, arguments["paths"])
            if name == "list_website_files":
                with self.claims.locked() as reservations:
                    return [{**entry, "reservation": reservations.get(entry["path"])} for entry in self.files()]
            if name == "read_website_file":
                return self.read(arguments["path"], arguments.get("offset", 0), arguments.get("limit", 32768))
            if name == "write_website_files":
                return self.write(arguments["files"], arguments["delete"])
            if name == "prepare_original_texts":
                return self.prepare_texts(arguments["page"], arguments["positions"])
            if name == "validate_implementation":
                return self.validate()
        raise ValueError("Unbekanntes Website-Goal-Werkzeug")

    def write(self, files, delete):
        names = {entry["path"] for entry in files} | set(delete)
        self.claims.require(self.owner, names)
        if any(self.digest(name) != self.revisions.get(name) for name in names):
            raise ValueError("Dateistand hat sich geändert. Datei erneut reservieren und lesen.")
        if any("{{" + kind + ":" in entry["content"] for entry in files for kind in ("text", "paragraphs", "items")):
            raise ValueError("React benötigt originalText(page, position) statt HTML-Textplatzhaltern")
        self.validation = None
        result = super().write(files, delete)
        self.written.update(names)
        format_project_files(self.workspace, [entry["path"] for entry in files])
        for name in names:
            self.revisions[name] = self.digest(name)
            path = self.workspace.site / name
            if path.is_file():
                website_text(path.read_text())
        return result

    def prepare_texts(self, page, positions):
        if type(page) is not int or not 0 <= page < len(self.source["pages"]):
            raise ValueError("Originalseite fehlt im aktuellen Erfassungsbestand")
        texts = self.source["pages"][page]["text"]
        if not positions or any(type(position) is not int or not 0 <= position < len(texts) for position in positions):
            raise ValueError(f"Originalseite {page}: gültige Textpositionen sind 0 bis {len(texts) - 1}")
        entries = {entry["path"]: entry for position in set(positions) for entry in constant_files(page, position, texts[position])}
        modules = [original_text_module(page, position, entries) for position in sorted(set(positions))]
        entries.update({entry["path"]: entry for entry in modules})
        for start in range(0, len(entries), 128):
            self.workspace.apply({"files": list(entries.values())[start : start + 128], "delete": []}, original_texts=True)
        format_project_texts(self.workspace, {name: entry for name, entry in entries.items() if name.endswith(".json")})
        format_project_files(self.workspace, [entry["path"] for entry in modules])
        return {
            "prepared": positions,
            "modules": [entry["path"] for entry in modules],
            "usage": "Importiere die benötigten .ts-Module direkt als default-Strings. Vite bettet nur verwendete Texte ein.",
        }

    def validate(self):
        entry = self.workspace.site / self.entry
        if not entry.is_file():
            raise ValueError("React-Einstieg fehlt: " + self.entry)
        environment = command_environment(self.workspace.site)
        try:
            output = run_command(["just", "goal-check", self.entry], self.workspace.site, environment, 300)
        except RunnerCommandError as error:
            raise AgentFileError(error.diagnostics or str(error), self.page["path"]) from None
        self.validation = {"entry": self.entry, "sha256": self.digest(self.entry), "output": output}
        return {"status": "PASSED", **self.validation}
