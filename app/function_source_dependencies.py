from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit
import posixpath
import re

from app.artifact_dependencies import ArtifactAddresses


def source_dependency_names(files, roots):
    roots = set(roots)
    selected, pending = set(), list(roots)
    while pending:
        name = pending.pop()
        if name in selected or name not in files:
            continue
        selected.add(name)
        content = files[name].decode("utf-8")
        if not name.endswith((".html", ".css", ".ts", ".tsx", ".js", ".json")):
            continue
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
            if target.endswith(".html") and target not in roots:
                continue
            candidates = [target] if PurePosixPath(target).suffix else [target, target + ".ts", target + ".tsx", target + "/index.ts"]
            if not path.startswith((".", "/")):
                candidates.extend([path, "node_modules/" + path, "node_modules/" + path + "/index.js"])
                candidates.extend(name for name in files if name.startswith("node_modules/" + path.rstrip("/") + "/"))
            pending.extend(candidate for candidate in candidates if candidate in files)
    return selected
