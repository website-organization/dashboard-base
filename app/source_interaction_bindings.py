import posixpath

from app.source_function_inventory import inventory_digest
from app.source_interaction_messages import navigation_messages, slideshow_messages
from app.source_interaction_modules import interaction_module
from app.source_navigation_data import source_navigation_data
from app.source_routes import page_routes
from app.source_slider_data import slider_source_controls, source_slider_data


def interaction_binding_files(review, observations):
    source = review["source"]
    library = {url: entry for entry in review.get("media_library", []) for url in [entry["url"], *entry.get("source_urls", [])]}
    files, bindings, routes, prepared = {}, [], page_routes(source), {}
    for index, page in enumerate(source["pages"]):
        selections = []
        if navigation := source_navigation_data(source, index, library):
            language = navigation["definition"]["language"]
            if language not in navigation_messages:
                raise ValueError("Originalnavigation benötigt ihre vollständig verfügbare eigene Sprachbedienung")
            selections.append(("NAVIGATION", navigation, navigation_messages[language], navigation["evidence"]["control"]))
        if slider_source_controls(page) and review.get("source_intent_policy") != 1:
            language = navigation["definition"]["language"] if navigation else page.get("language")
            if language not in slideshow_messages or index not in observations:
                raise ValueError("Original-Bilderfolge benötigt ihre eigene vollständig erfasste Sprach- und Zustandsbedienung")
            for slider in source_slider_data(source, index, observations[index], library):
                selections.append(("SLIDESHOW", slider, slideshow_messages[language], slider["control"]))
        for kind, entry, messages, control in selections:
            definition = {key: value for key, value in entry["definition"].items() if key != "current"}
            language_targets = {}
            if kind == "NAVIGATION":
                directory = posixpath.dirname(routes[page["url"]]) or "."
                language_targets = {link["language"]: posixpath.relpath(link["href"], directory) for link in definition["languages"]}
                definition["languages"] = [{**link, "href": ""} for link in definition["languages"]]
            identity = inventory_digest({"policy": 2 if kind == "SLIDESHOW" else 1, "kind": kind, "definition": definition, "messages": messages})
            prefix = "source-interaction-" + identity[:16]
            if identity not in prepared:
                module = interaction_module(files, prefix, kind, definition, messages, entry["media"])
                prepared[identity] = module
            bindings.append(
                {
                    "source_page": index,
                    "page": routes[page["url"]],
                    "control": control,
                    "kind": kind,
                    "prefix": prefix,
                    "module": prepared[identity],
                    "mount_selector": '[data-source-interaction-root="' + prefix + '"]',
                    "root_relative": posixpath.relpath(".", posixpath.dirname(routes[page["url"]]) or ".") + "/",
                    "source_sha256": identity,
                    "files": sorted(name for name in files if name.startswith(prefix + "/")),
                    "media": [{"path": asset["path"], "sha256": asset["sha256"]} for asset in entry["media"]],
                    "media_reference_policy": 1,
                    "original_targets": entry["original_targets"],
                    "language_targets": language_targets,
                    **(
                        {"image_alternatives": [{"path": asset["path"], "file_sha256": asset["sha256"]} for asset in entry["media"]]}
                        if kind == "SLIDESHOW"
                        else {}
                    ),
                    "original_evidence": entry.get("evidence", {"parameters": entry.get("parameters")}),
                    "decisions": entry.get("decisions", []),
                    "complete_function_approval": False,
                }
            )
    return files, bindings
