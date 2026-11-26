import posixpath
from collections import defaultdict
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.agent_files import AgentFileError, website_path
from app.source_routes import page_routes


def static_alias_path(address):
    url = urlsplit(address)
    path = url.path.strip("/")
    if url.scheme not in {"http", "https"} or url.query or not path or "//" in url.path or not url.path.startswith("/"):
        return None
    parts = PurePosixPath(path).parts
    if not parts or parts[0] in {"api", "assets", "pages"} or any(part in {".", ".."} for part in path.split("/")):
        return None
    if any(part.endswith(".html") for part in parts[:-1]) or path.endswith(".html") and url.path.endswith("/"):
        return None
    if PurePosixPath(path).suffix and not path.endswith(".html"):
        return None
    filename = path if path.endswith(".html") else path + "/index.html"
    try:
        return website_path(filename)
    except AgentFileError:
        return None


def original_alias_entries(source, routes):
    owners, by_page = defaultdict(set), {}
    for index, page in enumerate(source["pages"]):
        original = urlsplit(page["url"])
        addresses = sorted({page["url"], *page.get("aliases", [])})
        own = [address for address in addresses if urlsplit(address).netloc.lower() == original.netloc.lower()]
        for address in own:
            parsed = urlsplit(address)
            owners[parsed.path.rstrip("/")].add(index)
        if len({urlsplit(address).path.rstrip("/") for address in own if not urlsplit(address).query}) > 1:
            by_page[index] = own
    result = {}
    generated_paths = set(routes.values())
    for index, addresses in by_page.items():
        target = routes[source["pages"][index]["url"]]
        entries = []
        for address in addresses:
            parsed = urlsplit(address)
            file = static_alias_path(address)
            if not file or file == target or len(owners[parsed.path.rstrip("/")]) != 1:
                continue
            paths = ("/" + file, "/" + file.removesuffix("/index.html"))
            if file in generated_paths or any(owners.get(name, {index}) != {index} for name in paths):
                continue
            entries.append({"original": address, "file": file, "relative_target": posixpath.relpath(target, posixpath.dirname(file) or ".")})
        if entries:
            result[index] = {
                "canonical_file": target,
                "entries": entries,
                "integration": (
                    "Der Host liefert statische Dateien. Ein Verzeichnis wird über seine index.html geöffnet. Plane die genannten HTML-Dateien "
                    "unter site_root und einen eigenen TypeScript-Einstieg. Jede Aliasdatei verlinkt mit relative_target auf die kanonische Datei. "
                    "Nutze den aufgelösten lokalen Link auch für location.replace, erhalte location.search und location.hash. "
                    "Ohne JavaScript bleibt der aussagekräftige Link bedienbar. Prüfe die Direktaufrufe und anschließend Medien und Navigation. "
                    "Plane keine eigenen HTTP-Weiterleitungsregeln, Serverkonfigurationen oder SPA-Fallbacks."
                ),
            }
    return result


def planned_alias_entries(state, source, routes=None):
    if not state or state.get("static_alias_policy") != 1:
        return {}
    return original_alias_entries(source, page_routes(source) if routes is None else routes)


def static_alias_link_issues(review, source, routes, documents):
    for index, alias in planned_alias_entries(review, source, routes).items():
        for name in dict.fromkeys(entry["file"] for entry in alias["entries"]):
            target = "https://website.invalid/" + alias["canonical_file"]
            if not any(link["url"] == target and link["text"].strip() for link in documents.get(name, {}).get("links", [])):
                yield {"path": name, "code": "static-alias-link-missing", "source_page": index, "expected": alias["canonical_file"]}


def static_alias_planning_policy(review):
    if review.get("rebuild_plan", {}).get("status") not in {"APPROVED", "PLANNED"} or review.get("static_alias_policy") == 1:
        return {"static_alias_policy": 1}
    return {}
