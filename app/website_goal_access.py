import hashlib
import json
import time

from app.agent_files import change_set, website_path
from app.job_process import check_process_job
from app.source_text_constants import constant_files
from app.source_text_modules import original_text_module
from app.technical_cleanup_access import TechnicalWebsiteAccess
from app.website_goal_formatting import formatted_goal_files
from app.website_goal_images import inspect_website_image
from app.website_goal_tools import maximum_implementation_input_characters
from app.website_goal_validation import validate_goal


class WebsiteGoalAccess(TechnicalWebsiteAccess):
    supports_image_inspection = True

    def __init__(self, workspace, source, page, claims, owner, mutation_lock, stopped):
        self.workspace, self.source, self.page = workspace, source, page
        self.claims, self.owner, self.mutation_lock, self.stopped = claims, owner, mutation_lock, stopped
        self.protected, self.pages = set(), {page["path"]}
        self.scope = None
        self.revisions, self.written, self.validation = {}, set(), None
        self.entry = "src/pages/" + page["id"] + "/main.tsx"
        self.inputs = {}
        self.encoded_inputs = {}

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
            key = arguments["name"]
            offset, limit = arguments["offset"], arguments["limit"]
            if type(offset) is not int or type(limit) is not int or offset < 0 or not 1 <= limit <= maximum_implementation_input_characters:
                raise ValueError(f"read_implementation_input benötigt offset >= 0 und limit zwischen 1 und {maximum_implementation_input_characters}")
            if key not in self.encoded_inputs:
                self.encoded_inputs[key] = json.dumps(self.inputs[key], ensure_ascii=False)
            value = self.encoded_inputs[key]
            content = value[offset : offset + limit]
            next_offset = min(len(value), offset + len(content))
            return {"characters": len(value), "offset": offset, "content": content, "next_offset": next_offset, "has_more": next_offset < len(value)}
        if name == "wait_for_files":
            paths = [website_path(path, media=getattr(self.claims, "media", False)) for path in arguments["paths"]]
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                check_process_job()
                if self.stopped.is_set() or all((self.workspace.site / path).is_file() for path in paths):
                    break
                self.stopped.wait(0.2)
            return {"ready": [path for path in paths if (self.workspace.site / path).is_file()]}
        if name == "inspect_website_image":
            return inspect_website_image(self, arguments)
        if name == "read_website_file":
            return self.read(arguments["path"], arguments.get("offset", 0), arguments.get("limit", 32768))
        if name == "list_website_files":
            return self.files()
        if name == "validate_implementation":
            return self.validate()
        if name == "claim_files":
            paths = arguments["paths"]
            if any(not self.writable(path) for path in paths):
                raise ValueError("Nur eigene Seite und bearbeitbare Projektdateien dürfen reserviert werden")
            with self.mutation_lock:
                result = self.claims.claim(self.owner, paths)
                self.revisions.update({path: self.digest(path) for path in result["claimed"]})
            return result
        if name == "release_files":
            return self.claims.release(self.owner, arguments["paths"])
        if name == "write_website_files":
            return self.write(arguments["files"], arguments["delete"])
        if name == "prepare_original_texts":
            return self.prepare_texts(arguments["page"], arguments["positions"])
        raise ValueError("Unbekanntes Website-Goal-Werkzeug")

    def write(self, files, delete):
        change_set({"files": files, "delete": delete})
        names = {entry["path"] for entry in files} | set(delete)
        if any(not self.writable(name) for name in names):
            raise ValueError("Nur eigene Seite und bearbeitbare Projektdateien dürfen gespeichert werden")
        self.claims.require(self.owner, names)
        if any("{{" + kind + ":" in entry["content"] for entry in files for kind in ("text", "paragraphs", "items")):
            raise ValueError("React benötigt originalText(page, position) statt HTML-Textplatzhaltern")
        files = formatted_goal_files(self.workspace, files)
        with self.mutation_lock:
            self.claims.require(self.owner, names)
            if any(self.digest(name) != self.revisions.get(name) for name in names):
                raise ValueError("Dateistand hat sich geändert. Datei erneut reservieren und lesen.")
            self.validation = None
            result = super().write(files, delete)
            self.written.update(names)
            for name in names:
                self.revisions[name] = self.digest(name)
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
        files = formatted_goal_files(self.workspace, list(entries.values()), original_texts=True)
        with self.mutation_lock:
            for start in range(0, len(files), 128):
                self.workspace.apply({"files": files[start : start + 128], "delete": []}, original_texts=True)
        return {
            "prepared": positions,
            "modules": [entry["path"] for entry in modules],
            "usage": "Importiere die benötigten .ts-Module direkt als default-Strings. Vite bettet nur verwendete Texte ein.",
        }

    def validate(self):
        return validate_goal(self)
