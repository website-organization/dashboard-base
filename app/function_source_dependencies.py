import posixpath
import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from app.artifact_dependencies import ArtifactAddresses
from app.source_text_constants import constant_marker


def source_dependency_names(files, roots):
    roots = set(roots)
    selected, pending = set(), list(roots)
    while pending:
        name = pending.pop()
        if name in selected or name not in files:
            continue
        selected.add(name)
        if not name.endswith((".html", ".css", ".ts", ".tsx", ".js", ".json")):
            continue
        content = files[name].decode("utf-8")
        prefix = "/".join(name.split("/")[:2]) + "/" if name.startswith("all_websites/") else ""
        for match in constant_marker.finditer(content):
            start, end = int(match[3]), int(match[4]) if match[4] else int(match[3]) + 1
            if not start < end <= start + 10000:
                raise ValueError("Ungültiger Textkonstantenbereich")
            for position in range(start, end):
                base = f"{prefix}source-texts/page-{match[2]}/text-{position}"
                pending.extend(path for path in files if path.startswith(base + ".") or path.startswith(base + "-part-"))
        if re.search(r"(?:import|fetch)\(\s*[^\s\"']|new\s+(?:Worker|URL)\(|\.(?:src|href|poster|srcset)\s*=\s*[^\"'\s]", content):
            return set(files)
        parser = ArtifactAddresses()
        if name.endswith(".html"):
            parser.feed(content)
            parser.close()
        addresses = [*parser.addresses, *re.findall(r"[\"']([^\"'\s<>]{1,4096})[\"']", content)]
        addresses.extend(value.strip("\"' ") for value in re.findall(r"url\(([^)]+)\)", content))
        for value in addresses:
            try:
                address = urlsplit(value)
            except ValueError:
                return set(files)
            if address.scheme or address.netloc or not address.path:
                continue
            path = unquote(address.path)
            target = path.lstrip("/") if path.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
            candidates = [target] if PurePosixPath(target).suffix else [target, target + ".ts", target + ".tsx", target + "/index.ts"]
            if not path.startswith((".", "/")):
                candidates.extend([path, "node_modules/" + path, "node_modules/" + path + "/index.js"])
                candidates.extend(name for name in files if name.startswith("node_modules/" + path.rstrip("/") + "/"))
            pending.extend(candidate for candidate in candidates if candidate in files)
    return selected
