import re


def panorama_presentation_paths(review, page):
    original = review["source"]["pages"][page["source_page"]]
    bindings = [entry for entry in review.get("panorama_bindings", []) if entry.get("source_page") == page["source_page"]]
    if len(bindings) != len(original.get("panoramas", [])):
        raise ValueError("Darstellungsprüfung benötigt sämtliche eigenen Panorama-Informationsseiten")
    names = [entry["path"] for entry in review["response"]["files"]]
    paths = []
    for binding in bindings:
        digest = binding.get("source_sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Panorama-Informationsseite benötigt ihre eigene Quellenbindung")
        prefix = "source-panorama-" + digest[:16]
        path = prefix + "/information.html"
        if (
            type(binding["source_page"]) is not int
            or binding.get("page") != page["path"]
            or binding.get("module") != prefix + "/tour.ts"
            or binding.get("path") != path
            or path in paths
            or names.count(path) != 1
        ):
            raise ValueError("Panorama-Informationsseite fehlt oder gehört nicht eindeutig zur eigenen Originalseite")
        paths.append(path)
    return paths
