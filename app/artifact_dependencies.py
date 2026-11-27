import hashlib
import posixpath
import re
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit


class ArtifactAddresses(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.addresses = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.addresses.extend(value for name, value in attrs if name in {"src", "href", "poster", "data"} and value)
        if values.get("srcset"):
            self.addresses.extend(part.strip().split()[0] for part in values["srcset"].split(",") if part.strip())


def artifact_dependencies(repository):
    files = repository.validated_release["files"]
    root = repository.root / "dist" / repository.slug
    dependencies = {}
    for name, digest in files.items():
        if PurePosixPath(name).suffix.lower() not in {".html", ".js", ".css", ".json"}:
            dependencies[name] = []
            continue
        content = (root / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("Abhängigkeitserfassung benötigt unveränderte Artefaktdateien")
        text = content.decode("utf-8")
        found, uncertain = set(), False
        addresses = ArtifactAddresses()
        if name.endswith(".html"):
            addresses.feed(text)
            addresses.close()
        literals = re.findall(r"[\"']([^\"'\s<>]{1,4096})[\"']|url\(([^)]+)\)", text)
        for value in [*(next(part for part in entry if part) for entry in literals), *addresses.addresses]:
            raw = value.strip().strip("\"'")
            try:
                address = urlsplit(raw)
            except ValueError:
                uncertain = True
                continue
            if address.scheme or address.netloc or not address.path:
                continue
            relative = unquote(address.path)
            candidates = [relative.lstrip("/"), posixpath.normpath(posixpath.join(posixpath.dirname(name), relative))]
            for target in candidates:
                if target in files:
                    found.add(target)
        dynamic = re.search(r"(?:import|fetch)\(\s*[^\s\"']|new\s+(?:Worker|URL)\(|\.(?:src|href|poster|srcset)\s*=\s*[^\"'\s]", text)
        dependencies[name] = sorted(files) if dynamic or uncertain else sorted(found)
    return dependencies


def page_artifact_files(review, page, plan):
    files = review.get("validated_artifact", {}).get("files", {})
    graph = review.get("artifact_dependencies")
    if graph is None:
        return {name: value for name, value in files.items() if name != ".website-release.json"}
    payload = review.get("function_contracts", {}).get(str(page["source_page"]), {}).get("payload", {})
    roots = {page["path"], *payload.get("information", {}).get("paths", []), *payload.get("presentation", {}).get("paths", [])}
    roots.update(entry["path"] for entry in payload.get("downloads", []))
    for case in plan["cases"]:
        for step in case["steps"]:
            value = step.get("value", "")
            if isinstance(value, str) and step["kind"] in {"url", "frame"}:
                address = urlsplit(value)
                target = unquote(address.path.lstrip("/") or "index.html")
                if target.endswith("/"):
                    target += "index.html"
                if target in files:
                    roots.add(target)
    pending, selected = list(roots), set()
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        if name not in files or name not in graph:
            return {key: value for key, value in files.items() if key != ".website-release.json"}
        selected.add(name)
        pending.extend(graph[name])
    return {name: files[name] for name in sorted(selected) if name != ".website-release.json"}
