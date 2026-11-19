import json
import re
from pathlib import Path, PurePosixPath


def referenced_function_libraries(repository, components):
    root = Path(repository)
    references = {
        reference
        for entry in components
        if entry["path"].endswith((".ts", ".tsx", ".css"))
        for reference in re.findall(r"(?:from\s*|import\s*)[\"']([^\"']+)[\"']", entry["content"])
        if not reference.startswith((".", "/"))
    }
    if len(references) > 32:
        raise ValueError("Zu viele gemeinsame Funktionsbibliotheken")
    result = {}
    total = 0
    for reference in sorted(references):
        parts = PurePosixPath(reference).parts
        length = 2 if reference.startswith("@") else 1
        name = "/".join(parts[:length])
        if not re.fullmatch(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*", name) or any(part in {".", ".."} for part in parts):
            raise ValueError("Gemeinsame Funktionsbibliothek benötigt einen begrenzten Paketnamen")
        package = root / "node_modules" / name
        manifest = package / "package.json"
        if package.is_symlink() or manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 131072:
            raise ValueError("Tatsächlich installierte gemeinsame Funktionsbibliothek fehlt")
        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("Gemeinsame Funktionsbibliothek benötigt ein Paketmanifest")
        main = metadata.get("main", "index.js")
        if not isinstance(main, str) or len(main) > 4096 or PurePosixPath(main).is_absolute() or ".." in PurePosixPath(main).parts:
            raise ValueError("Gemeinsame Funktionsbibliothek benötigt eine eigene lokale Einstiegsdatei")
        paths = [manifest, package / main, package.joinpath(*parts[length:])] if len(parts) > length else [manifest, package / main]
        for path in paths:
            if (
                not path.resolve().is_relative_to(package.resolve())
                or path.is_symlink()
                or not path.is_file()
                or path.suffix not in {".json", ".js", ".mjs", ".cjs", ".css"}
                or path.stat().st_size > (524288 if path.suffix in {".js", ".mjs", ".cjs"} else 131072)
            ):
                raise ValueError("Gemeinsame Funktionsbibliothek besitzt keine begrenzte eigene lesbare Implementierung")
            label = path.relative_to(root).as_posix()
            if label not in result:
                total += path.stat().st_size
                if len(result) >= 64 or total > 786432:
                    raise ValueError("Gemeinsame Funktionsbibliotheken überschreiten den unabhängigen Prüfbereich")
                result[label] = path.read_text(encoding="utf-8")
    return [{"path": path, "content": content} for path, content in sorted(result.items())]
