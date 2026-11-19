import hashlib
import json
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError, change_set, media_extensions, website_path, website_slug, website_text
from app.website_limits import maximum_website_bytes, maximum_website_file_bytes, maximum_website_files


class AgentWorkspace:
    def __init__(self, root, slug):
        self.root = Path(root)
        self.slug = website_slug(slug)
        self.site = self.root / "all_websites" / self.slug
        self.site.mkdir(parents=True, mode=0o700)

    def inventory(self):
        result = {}
        total = 0
        for path in sorted(self.site.rglob("*")):
            if path.is_symlink() or not path.is_dir() and not path.is_file():
                raise AgentFileError("Nur reguläre Website-Dateien erlaubt")
            if path.is_dir():
                continue
            name = website_path(path.relative_to(self.site).as_posix(), media=True)
            size = path.stat().st_size
            total += size
            if size > maximum_website_file_bytes or total > maximum_website_bytes or len(result) >= maximum_website_files:
                raise AgentFileError("Website-Workspace ist zu groß")
            result[name] = size
        return result

    def files(self, text_only=False):
        return {
            name: (self.site / name).read_bytes() for name in self.inventory() if not text_only or Path(name).suffix.lower() not in media_extensions
        }

    def snapshot(self):
        result = []
        for name, size in self.inventory().items():
            path = self.site / name
            entry = {"path": name}
            if Path(name).suffix.lower() in media_extensions:
                with path.open("rb") as source:
                    entry["sha256"] = hashlib.file_digest(source, "sha256").hexdigest()
                entry["bytes"] = size
            else:
                content = path.read_bytes()
                entry["sha256"] = hashlib.sha256(content).hexdigest()
                try:
                    text = content.decode("utf-8")
                except UnicodeError:
                    raise AgentFileError("Website-Text ist nicht UTF-8") from None
                website_text(text)
                entry["content"] = text
            result.append(entry)
        return result

    def apply(self, response):
        replacements, deleted = change_set(response)
        previous = self.inventory()
        prospective = {name: content for name, content in previous.items() if name not in deleted}
        prospective.update({name: len(content) for name, content in replacements.items()})
        if not prospective.get("index.html"):
            raise AgentFileError("Website-Einstiegsseite fehlt")
        if any(name not in previous for name in deleted):
            raise AgentFileError("Explizit gelöschte Website-Datei fehlt")
        if len(prospective) > maximum_website_files or sum(prospective.values()) > maximum_website_bytes:
            raise AgentFileError("Website-Workspace ist zu groß")
        names = set(prospective)
        if any(parent.as_posix() in names for name in names for parent in Path(name).parents if parent != Path(".")):
            raise AgentFileError("Datei- und Verzeichnispfade widersprechen sich")
        if any((self.site / name).is_dir() for name in replacements):
            raise AgentFileError("Vorhandenes Verzeichnis darf nicht als Datei überschrieben werden")
        for name in deleted:
            (self.site / name).unlink()
        for name, content in replacements.items():
            target = self.site / name
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with target.open("wb") as output:
                os.chmod(target, 0o600)
                output.write(content)
        return self.snapshot()

    def fingerprint(self):
        return hashlib.sha256(json.dumps(self.snapshot(), sort_keys=True, ensure_ascii=True).encode()).hexdigest()

    def receive_media(self, replacements):
        previous = self.inventory()
        for name, content in replacements.items():
            website_path(name, media=True)
            valid = Path(name).suffix.lower() in media_extensions and isinstance(content, bytes)
            if not valid or not 0 < len(content) <= maximum_website_file_bytes:
                raise AgentFileError("Begrenzte binäre Mediendatei erforderlich")
        prospective = {**previous, **{name: len(content) for name, content in replacements.items()}}
        if len(prospective) > maximum_website_files or sum(prospective.values()) > maximum_website_bytes:
            raise AgentFileError("Website-Medien überschreiten die Dateigrenzen")
        names = set(prospective)
        if any(parent.as_posix() in names for name in names for parent in Path(name).parents if parent != Path(".")):
            raise AgentFileError("Medienpfade widersprechen vorhandenen Dateien")
        if any((self.site / name).is_dir() for name in replacements):
            raise AgentFileError("Mediendatei darf kein Verzeichnis ersetzen")
        for name, content in replacements.items():
            target = self.site / name
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            target.write_bytes(content)
            target.chmod(0o600)


@contextmanager
def agent_workspace(slug, source=None, directory=None):
    website_slug(slug)
    with TemporaryDirectory(prefix="website-agent-", dir=directory) as temporary:
        workspace = AgentWorkspace(temporary, slug)
        if source is not None:
            origin = Path(source)
            if origin.name != slug or origin.is_symlink() or not origin.is_dir():
                raise AgentFileError("Nur das zugeordnete Website-Verzeichnis darf eingelesen werden")
            total, count = 0, 0
            for path in sorted(origin.rglob("*")):
                if path.is_symlink() or not path.is_file() and not path.is_dir():
                    raise AgentFileError("Verknüpfungen und besondere Dateien sind nicht erlaubt")
                if path.is_dir():
                    continue
                name = website_path(path.relative_to(origin).as_posix(), media=True)
                size = path.stat().st_size
                total, count = total + size, count + 1
                if size > maximum_website_file_bytes or total > maximum_website_bytes or count > maximum_website_files:
                    raise AgentFileError("Website-Workspace ist zu groß")
                target = workspace.site / name
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                shutil.copyfile(path, target)
                target.chmod(0o600)
            workspace.snapshot()
        yield workspace
