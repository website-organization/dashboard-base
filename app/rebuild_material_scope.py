import json
import posixpath
import re
from urllib.parse import urldefrag

from app.rebuild_component_history import ComponentHistory
from app.rebuild_map_handlers import scope_map_handlers
from app.rebuild_module_imports import module_candidates, prepared_relative_imports
from app.source_maps import original_maps


def scope_planning_receipts(selected, page_index):
    scope_map_handlers(selected, page_index)
    prototypes = [entry for entry in selected.pop("planning_prototypes", []) if entry["source_page"] == page_index]
    if prototypes:
        selected["planning_prototypes"] = prototypes


def original_material_values(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from original_material_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from original_material_values(child)


def opaque_module_dependencies(content):
    pattern = r"\b(?:import|require|importScripts)\s*\(|\bimport\.meta\.(?:glob|url)|@import|\burl\s*\(|\bnew\s+(?:Shared)?Worker\s*\("
    return re.search(pattern, content)


def component_dependency_paths(components, roots):
    entries = {entry["path"]: entry for entry in components}
    selected, pending = set(), list(roots)
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        if name not in entries:
            return None
        selected.add(name)
        entry = entries[name]
        if "content" not in entry or name.startswith("node_modules/"):
            continue
        text = entry["content"]
        if opaque_module_dependencies(text):
            return None
        references = re.findall(r"(?:from\s*|import\s*)[\"']([^\"']+)[\"']", text)
        for reference in references:
            if reference.startswith("."):
                path = posixpath.normpath(posixpath.join(posixpath.dirname(name), reference))
                matching = [candidate for candidate in module_candidates(path) if candidate in entries]
                if len(matching) != 1:
                    return None
                pending.extend(matching)
            else:
                parts = reference.split("/")
                length = 2 if reference.startswith("@") else 1
                package = "node_modules/" + "/".join(parts[:length])
                manifest = package + "/package.json"
                if manifest not in entries or "content" not in entries[manifest]:
                    return None
                metadata = json.loads(entries[manifest]["content"])
                main = metadata.get("main", "index.js")
                if not isinstance(main, str):
                    return None
                pending.extend([manifest, posixpath.normpath(package + "/" + main)])
                if len(parts) > length:
                    pending.append(package + "/" + "/".join(parts[length:]))
    return selected


def scoped_component_paths(materials, original, selected, page_index):
    if materials.get("phase") == "ORIGINAL_PLANNING":
        return None
    roots = []
    roots.extend("shared/" + entry["kind"].lower() + ".ts" for entry in selected.get("interactions", []))
    for field, root in [("panoramas", "panorama"), ("catalogs", "catalog"), ("location_collections", "location-collection")]:
        if selected[field]:
            roots.append("shared/" + root + ".ts")
    if original.get("embedded_maps"):
        roots.append("shared/location-collection.ts")
    if original_maps(original):
        roots.append("shared/location-map.ts")
    if selected["form_backend"]:
        covered = {form["form_id"] for form in selected.get("preview_form_service", {}).get("forms", [])}
        expected = {f"p{page_index}:form{index}" for index in range(len(original.get("forms", [])))}
        if not expected or expected != covered:
            return None
    available = {entry["path"] for entry in materials["components"]}
    files = selected.get("files", {})
    media = {entry["path"] for entry in selected.get("media", []) if entry.get("sha256") and files.get(entry["path"]) == entry["sha256"]}
    for module in selected.get("module_sources", []):
        directory = posixpath.dirname(module["path"])

        def known_asset(match, directory=directory):
            path = posixpath.normpath(posixpath.join(directory, match[2]))
            return "" if path in media else match[0]

        pattern = r"""\bnew\s+URL\(\s*(["'])(\.{1,2}/[\w./-]+)(?:\?no-inline)?\1\s*,\s*import\.meta\.url\s*\)"""
        content = re.sub(pattern, known_asset, module["content"])
        if opaque_module_dependencies(content) or re.search(r"""(?:from\s*|import\s*)["'][^.]""", content):
            return None
    for _, _, target in prepared_relative_imports(selected):
        matches = [path for path in module_candidates(target) if path in available]
        if target.startswith("shared/") and len(matches) != 1:
            return None
        roots.extend(matches)
    return component_dependency_paths(materials["components"], roots)


def scope_component_materials(materials, original, selected, page_index, history):
    history = history or ComponentHistory(materials, {})
    digest, selected["components"] = history.scope(materials, scoped_component_paths(materials, original, selected, page_index))
    if "components_sha256" in materials:
        selected["components_sha256"] = digest


def scope_prepared_files(materials, original, selected):
    values = set(original_material_values(original))
    bindings = [entry for key in ["panoramas", "catalogs", "location_collections", "interactions"] for entry in selected.get(key, [])]
    media = {entry["path"]: entry for entry in materials["media"]}
    required = [entry for binding in bindings for entry in binding.get("media", [])]
    if any(entry["path"] not in media or entry.get("sha256") != media[entry["path"]].get("sha256") for entry in required):
        raise ValueError("Seitenspezifische Funktionsplanung benötigt ihre unveränderten gebundenen Bilder")
    paths = {entry["path"] for entry in required}
    selected["media"] = [entry for entry in materials["media"] if entry["path"] in paths or values & {entry["url"], *entry.get("source_urls", [])}]
    addresses = {urldefrag(value)[0] for value in values if value.startswith(("https://", "http://"))}
    selected["downloads"] = [entry for entry in materials.get("downloads", []) if entry["url"] in addresses]
    if "files" not in materials:
        return
    paths = {entry["path"] for entry in selected["media"]}
    paths.update(entry["path"] for entry in selected["downloads"] if entry.get("kind") == "FILE")
    paths.update(entry["path"] for entry in bindings if "path" in entry)
    prefixes = [entry["module"].rsplit("/", 1)[0] + "/" for entry in bindings]
    paths.update(entry["module"] for entry in bindings)
    paths.update(name for name in materials["files"] if name.endswith(".ts") and any(name.startswith(prefix) for prefix in prefixes))
    selected["files"] = {name: digest for name, digest in materials["files"].items() if name in paths}
    if formatting := materials.get("prepared_text_formatting"):
        selected["prepared_text_formatting"] = {
            **formatting,
            "files": {name: entry for name, entry in formatting["files"].items() if name in selected["files"]},
        }
