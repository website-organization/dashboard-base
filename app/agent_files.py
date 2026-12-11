import re
from pathlib import PurePosixPath

from app.website_limits import maximum_website_files, maximum_website_text_bytes

text_extensions = {".html", ".css", ".ts", ".tsx", ".svg", ".json", ".txt"}
download_extensions = {".zip", ".doc", ".xls", ".ppt", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".rtf", ".csv", ".bin", ".xml"}
media_extensions = download_extensions | {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".ico",
    ".woff2",
    ".mp4",
    ".svgz",
    ".avif",
    ".webm",
    ".ogg",
    ".wav",
    ".mp3",
    ".pdf",
}
maximum_file_lines = 150
maximum_line_characters = 150
maximum_file_text_bytes = 131072


class AgentFileError(ValueError):
    def __init__(self, message="", path="index.html"):
        super().__init__(message)
        self.path = path if isinstance(path, str) and re.fullmatch(r"[A-Za-z0-9_./-]{1,150}", path) else "index.html"


class AgentResponseError(AgentFileError):
    pass


class AgentFileLimitError(AgentFileError):
    def __init__(self, path="index.html", actual=None):
        super().__init__("Website-Dateigrenze überschritten", path)
        self.actual = actual or {}


def website_slug(value):
    if not isinstance(value, str) or len(value) > 80 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise AgentFileError("Ungültiger Website-Slug")
    return value


def website_path(value, media=False):
    if not isinstance(value, str) or len(value) > 150 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*", value):
        raise AgentFileError("Ungültiger Website-Dateipfad")
    path = PurePosixPath(value)
    extensions = text_extensions | media_extensions if media else text_extensions
    allowed = path.suffix in extensions or media and path.suffix.lower() in media_extensions
    if not allowed or any(part.lower() in {"node_modules", "all_websites", "dist"} for part in path.parts):
        raise AgentFileError("Nur Website-Inhalte sind erlaubt", value)
    if path.name.lower() in {"package.json", "package-lock.json", "npm-shrinkwrap.json", "tsconfig.json", "jsconfig.json", "deno.json"}:
        raise AgentFileError("Paket- und Build-Konfigurationen gehören ins Repository-Root", value)
    if ".config." in path.name.lower() or path.name.lower().startswith("tsconfig."):
        raise AgentFileError("Build-Konfigurationen dürfen nicht vom Agenten verändert werden", value)
    return value


def website_text(value):
    if not isinstance(value, str):
        raise AgentFileError("UTF-8-Website-Inhalt erforderlich")
    if "\x00" in value:
        raise AgentFileError("Website-Inhalt enthält unzulässige Nullzeichen (U+0000)")
    try:
        encoded = value.encode("utf-8")
    except UnicodeError:
        raise AgentFileError("Ungültiger UTF-8-Inhalt") from None
    lines = value.splitlines()
    actual = {"bytes": len(encoded), "lines": len(lines), "longest_line": max(map(len, lines), default=0)}
    if actual["bytes"] > maximum_file_text_bytes:
        raise AgentFileLimitError(actual=actual)
    return encoded


def check_website_text_style(value, path):
    lines = value.splitlines()
    actual = {"lines": len(lines), "longest_line": max(map(len, lines), default=0)}
    if actual["lines"] > maximum_file_lines or actual["longest_line"] > maximum_line_characters:
        raise AgentFileLimitError(path, actual)


def change_set(value):
    if not isinstance(value, dict) or set(value) != {"files", "delete"}:
        raise AgentFileError("Dateiänderungen und explizite Löschliste erforderlich")
    if not isinstance(value["files"], list) or not isinstance(value["delete"], list):
        raise AgentFileError("Website-Dateilisten erforderlich")
    if len(value["files"]) + len(value["delete"]) > maximum_website_files:
        raise AgentFileError("Zu viele Website-Dateiänderungen")
    files, deleted = {}, set()
    for entry in value["files"]:
        if not isinstance(entry, dict) or set(entry) != {"path", "content"}:
            raise AgentFileError("Ungültige Dateiänderung")
        path = website_path(entry["path"])
        if path in files:
            raise AgentFileError("Doppelte Dateiänderung")
        try:
            files[path] = website_text(entry["content"])
        except AgentFileLimitError as error:
            raise AgentFileLimitError(path, error.actual) from None
        except AgentFileError as error:
            raise AgentFileError(path + ": " + str(error), path) from None
    for entry in value["delete"]:
        path = website_path(entry, media=True)
        if path in deleted or path in files:
            raise AgentFileError("Widersprüchliche Dateiänderungen")
        deleted.add(path)
    if sum(map(len, files.values())) > maximum_website_text_bytes:
        raise AgentFileError("Website-Änderungen sind zu groß")
    if "index.html" in deleted:
        raise AgentFileError("Website-Einstiegsseite darf nicht gelöscht werden")
    return files, deleted


def scoped_changes(value, slug):
    from app.agent_media import media_changes

    prefix = f"all_websites/{website_slug(slug)}/"
    if not isinstance(value, dict) or not {"files", "delete"} <= set(value) or set(value) - {"files", "delete", "media"}:
        raise AgentFileError("Dateiänderungen und explizite Löschliste erforderlich")
    if not isinstance(value["files"], list) or not isinstance(value["delete"], list):
        raise AgentFileError("Website-Dateilisten erforderlich")

    def relative_path(path):
        return path[len(prefix) :] if isinstance(path, str) and path.startswith(prefix) else path

    result = {
        "files": [
            {**entry, "path": relative_path(entry["path"])} if isinstance(entry, dict) and "path" in entry else entry for entry in value["files"]
        ],
        "delete": [relative_path(path) for path in value["delete"]],
    }
    change_set(result)
    if "media" in value:
        if not isinstance(value["media"], list):
            raise AgentFileError("Medienliste erforderlich")
        entries = [{**entry, "path": relative_path(entry.get("path"))} if isinstance(entry, dict) else entry for entry in value["media"]]
        result["media"] = media_changes(entries)
    return result
