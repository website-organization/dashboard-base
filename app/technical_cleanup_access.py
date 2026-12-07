from pathlib import Path, PurePosixPath

from app.admin_change_identity import website_code_directory
from app.admin_change_workspace import AdminChangeWorkspace
from app.build_artifact_files import read_artifact_file
from app.website_project_files import project_configuration
from app.website_project_workspace import WebsiteProjectWorkspace


class TechnicalWebsiteAccess:
    def __init__(self, manifest):
        self.scope = manifest.get("scope")
        workspace_type = AdminChangeWorkspace if self.scope is not None else WebsiteProjectWorkspace
        self.workspace = workspace_type.__new__(workspace_type)
        self.workspace.directory = Path(manifest["directory"])
        self.workspace.site = (
            website_code_directory(self.workspace.directory) if self.scope is not None else self.workspace.directory / "website-code"
        )
        self.workspace.slug = manifest["slug"]
        self.protected = set(manifest["protected"])
        self.pages = set(manifest["pages"])

    def files(self):
        root = self.workspace.site
        names = set(self.workspace.inventory()) | project_configuration
        names.update(path.relative_to(root).as_posix() for path in (root / "scripts").rglob("*") if path.is_file())
        return [
            {"path": name, "bytes": (root / name).stat().st_size, "writable": self.writable(name)}
            for name in sorted(names)
            if (root / name).is_file()
        ]

    def writable(self, name):
        if self.scope is not None and name in self.scope["existing"] and name not in self.scope["files"]:
            return False
        return (
            name not in project_configuration
            and name not in self.protected
            and not name.startswith("scripts/")
            and (self.scope is not None or not name.startswith("source-texts/"))
            and PurePosixPath(name).suffix in {".html", ".css", ".ts", ".tsx", ".json", ".svg", ".txt"}
        )

    def read(self, name, offset=0, limit=32768):
        root = self.workspace.site
        path = PurePosixPath(name)
        if path.is_absolute() or any(part in {".", ".."} for part in path.parts) or "\\" in name:
            raise ValueError("Dateipfad muss zum eigenen Website-Code gehören")
        if any((root / parent).is_symlink() for parent in [path, *path.parents]):
            raise ValueError("Website-Dateien dürfen keine Verknüpfungen sein")
        if name not in {entry["path"] for entry in self.files()}:
            raise ValueError("Datei gehört nicht zum eigenen Website-Projekt")
        if type(offset) is not int or type(limit) is not int or offset < 0 or not 1 <= limit <= 32768:
            raise ValueError("Ungültiger Lesebereich")
        content = read_artifact_file(root / name, 1048576).decode("utf-8")
        return {"path": name, "offset": offset, "characters": len(content), "content": content[offset : offset + limit]}

    def write(self, files, delete):
        names = {entry["path"] for entry in files} | set(delete)
        if any(not self.writable(name) for name in names):
            raise ValueError("Prüfregeln, Konfigurationen, Originaltexte und Medien bleiben unverändert")
        if any(name.endswith(".html") for name in delete) or any(name.endswith(".html") and name not in self.pages for name in names):
            raise ValueError("Technische Korrektur darf keine Seiten anlegen oder entfernen")
        self.workspace.apply({"files": files, "delete": delete})
        return {"written": [entry["path"] for entry in files], "deleted": delete}
