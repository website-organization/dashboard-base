from pathlib import PurePosixPath

from app.admin_change_images import image_metadata, image_suffixes, image_tool, sharpen_image
from app.admin_change_validation import validate_admin_goal_syntax, validate_admin_text
from app.job_process import check_process_job
from app.source_text_formatting import format_project_files
from app.website_goal_access import WebsiteGoalAccess
from app.website_goal_tools import goal_tools
from app.website_project_files import project_configuration, validate_project_imports


class AdminChangeAccess(WebsiteGoalAccess):
    code_only = True
    allow_media = False

    def __init__(self, workspace, task, claims, owner, mutation_lock, stopped):
        super().__init__(workspace, {"pages": []}, {"id": task["id"], "path": task["files"][0]}, claims, owner, mutation_lock, stopped)
        self.task = task

    def tools(self):
        return [entry for entry in goal_tools() if entry["name"] != "prepare_original_texts"] + ([image_tool()] if self.allow_media else [])

    def call(self, name, arguments):
        if name != "sharpen_website_image" or not self.allow_media:
            return super().call(name, arguments)
        check_process_job()
        if self.stopped.is_set():
            raise ValueError("Website-Goal wurde unterbrochen")
        self.claims.renew(self.owner)
        with self.mutation_lock:
            return sharpen_image(self, arguments)

    def read(self, name, offset=0, limit=32768):
        if PurePosixPath(name).suffix.lower() in image_suffixes:
            if name not in self.workspace.inventory():
                raise ValueError("Bild gehört nicht zur aktuellen Website")
            return {"path": name, **image_metadata(self.workspace.site / name)}
        return super().read(name, offset, limit)

    def writable(self, name):
        return (
            name in self.task["files"]
            and name not in project_configuration
            and not name.startswith("scripts/")
            and PurePosixPath(name).suffix.lower()
            in {".html", ".css", ".ts", ".tsx", ".json", ".svg", ".txt"} | (image_suffixes if self.allow_media else set())
        )

    def write(self, files, delete):
        if any(PurePosixPath(entry["path"]).suffix.lower() in image_suffixes for entry in files):
            raise ValueError("Binäre Bilder ausschließlich in der Medienaufbereitung bearbeiten, nicht als Text schreiben")
        names = {entry["path"] for entry in files} | set(delete)
        if any(not self.writable(name) for name in names):
            raise ValueError("Nur die im Änderungs-Goal geplanten Website-Dateien dürfen bearbeitet werden")
        self.claims.require(self.owner, names)
        if any(self.digest(name) != self.revisions.get(name) for name in names):
            raise ValueError("Dateistand hat sich geändert. Erneut reservieren und lesen.")
        self.validation = None
        self.workspace.apply({"files": files, "delete": delete})
        self.written.update(names)
        format_project_files(self.workspace, [entry["path"] for entry in files])
        for name in names:
            self.revisions[name] = self.digest(name)
            path = self.workspace.site / name
            if path.is_file():
                image_metadata(path) if path.suffix.lower() in image_suffixes else validate_admin_text(path)
        return {"written": [entry["path"] for entry in files], "deleted": delete}

    def validate(self):
        validate_project_imports(self.workspace.site)
        for name in self.written:
            path = self.workspace.site / name
            if path.is_file():
                image_metadata(path) if path.suffix.lower() in image_suffixes else validate_admin_text(path)
        syntax = validate_admin_goal_syntax(self.workspace, self.written)
        self.validation = {"files": sorted(self.written), "output": "Dateistand, Dateigrenzen und Importpfade geprüft. " + syntax}
        return {"status": "PASSED", **self.validation}
