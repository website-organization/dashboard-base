from pathlib import Path

from app.source_function_inventory import inventory_digest
from app.source_function_libraries import referenced_function_libraries


def shared_function_components(repository):
    root = Path(repository) / "shared"
    if not root.exists():
        return []
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Gemeinsame Website-Komponenten benötigen ein reguläres eigenes Verzeichnis")
    result, total = [], 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_dir() and not path.is_file():
            raise ValueError("Gemeinsame Website-Komponenten enthalten einen unzulässigen Dateityp")
        if not path.is_file() or path.suffix not in {".ts", ".tsx", ".css"}:
            continue
        size = path.stat().st_size
        total += size
        if size > 131072 or total > 524288 or len(result) >= 64:
            raise ValueError("Gemeinsame Website-Komponenten überschreiten den unabhängigen Prüfbereich")
        content = path.read_text(encoding="utf-8")
        result.append({"path": "shared/" + path.relative_to(root).as_posix(), "content": content})
    libraries = referenced_function_libraries(repository, result)
    if total + sum(len(entry["content"].encode()) for entry in libraries) > 524288 or len(result) + len(libraries) > 64:
        raise ValueError("Gemeinsame Funktionsbibliotheken überschreiten den unabhängigen Prüfbereich")
    return [*result, *libraries]


def function_website_identity(site_sha256, components, information=None):
    return inventory_digest({"site_sha256": site_sha256, "shared_components": components, "original_media_information": information or []})
