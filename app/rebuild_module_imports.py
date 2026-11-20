import hashlib
import posixpath
import re


def resolved_prepared_imports(materials):
    layout = materials.get("repository_layout")
    modules = materials.get("module_sources", [])
    if not modules:
        return []
    if not isinstance(layout, dict) or layout.get("prepared_paths_relative_to") != "site_root":
        raise ValueError("Importzuordnung benötigt die tatsächliche vorbereitete Repository-Struktur")
    root = layout["site_root"]
    files = {posixpath.join(root, entry["path"]): entry["sha256"] for entry in modules}
    files.update(
        {entry["path"]: hashlib.sha256(entry["content"].encode()).hexdigest() for entry in materials.get("components", []) if "content" in entry}
    )
    result = []
    for entry in modules:
        if not entry["path"].endswith((".ts", ".tsx")):
            continue
        content = entry["content"]
        if hashlib.sha256(content.encode()).hexdigest() != entry["sha256"]:
            raise ValueError("Importzuordnung benötigt unveränderte vorbereitete Modultexte")
        name = posixpath.join(root, entry["path"])
        for reference in re.findall(r"(?:from\s*|import\s*)[\"'](\.[^\"']+)[\"']", content):
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), reference))
            candidates = [target, target + ".ts", target + ".tsx", target + "/index.ts"]
            if target.endswith(".js"):
                candidates.extend([target[:-3] + ".ts", target[:-3] + ".tsx"])
            matching = [value for value in candidates if value in files and not value.startswith("../")]
            resolved = matching[0] if len(matching) == 1 else None
            result.append(
                {
                    "from_module": name,
                    "specifier": reference,
                    "normalized_path": target,
                    "resolved_module": resolved,
                    "target_sha256": files[resolved] if resolved else None,
                    "status": "RESOLVED" if resolved else "UNRESOLVED",
                }
            )
    return result
