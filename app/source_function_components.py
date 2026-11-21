import hashlib
import re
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
        if size > 131072 or total > 524288 or len(result) >= 128:
            raise ValueError("Gemeinsame Website-Komponenten überschreiten den unabhängigen Prüfbereich")
        content = path.read_text(encoding="utf-8")
        result.append({"path": "shared/" + path.relative_to(root).as_posix(), "content": content})
    libraries = referenced_function_libraries(repository, result)
    if total + sum(len(entry["content"].encode()) for entry in libraries) > 786432 or len(result) + len(libraries) > 128:
        raise ValueError("Gemeinsame Funktionsbibliotheken überschreiten den unabhängigen Prüfbereich")
    return [*result, *libraries]


def function_website_identity(site_sha256, components, information=None, downloads=None, form_backend=None):
    return inventory_digest(
        {
            "site_sha256": site_sha256,
            "shared_components": components,
            "original_media_information": information or [],
            "original_downloads": downloads or [],
            "form_backend": form_backend,
        }
    )


def function_component_brief(components, complete_library_limit=16384):
    result = []
    for entry in components:
        content = entry["content"]
        if (
            not entry["path"].startswith("node_modules/")
            or len(content) <= complete_library_limit
            or not entry["path"].endswith((".js", ".mjs", ".cjs"))
        ):
            result.append(entry)
            continue
        matches = list(re.finditer(r"(?:className|innerHTML|textContent|addEventListener|contextmenu|aria-|role[\"'])", content))
        ranges = [(0, min(512, len(content)))]
        for match in matches:
            start, end = max(0, match.start() - 200), min(len(content), match.end() + 600)
            if start <= ranges[-1][1]:
                ranges[-1] = (ranges[-1][0], max(end, ranges[-1][1]))
            else:
                ranges.append((start, end))
        excerpts, total = [], 0
        for start, end in ranges:
            if total + end - start > 24576:
                break
            excerpts.append({"offset": start, "content": content[start:end]})
            total += end - start
        result.append(
            {
                "path": entry["path"],
                "source_sha256": hashlib.sha256(content.encode()).hexdigest(),
                "partial": True,
                "source_characters": len(content),
                "excerpts": excerpts,
            }
        )
    return result
