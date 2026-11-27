from app.source_catalog_capture import collect_catalog
from app.source_http import SourceUnavailable
from app.source_panorama import collect_panorama
from app.source_scripts import collect_scripts
from app.source_styles import collect_styles
from app.source_umap_capture import collect_umap


def enrich_captured_page(page, reader, deadline, caches, checkpoint):
    completed = page.setdefault("capture_steps", [])
    failures = []
    styles, scripts, panoramas, catalogs, maps = caches
    actions = {
        "styles": lambda: collect_styles(page, deadline, styles),
        "scripts": lambda: collect_scripts(page, deadline, scripts),
        "panoramas": lambda: collect_panorama(page, deadline, scripts, panoramas),
        "catalogs": lambda: collect_catalog(page, deadline, scripts, catalogs, parallel=reader.executor is not None),
        "maps": lambda: collect_umap(page, deadline, maps),
    }
    for name, action in actions.items():
        if name in completed:
            continue
        if name in {"panoramas", "catalogs", "maps"} and "scripts" not in completed:
            failures.append(name + ": Originalskripte noch nicht vollständig erfasst")
            continue
        try:
            action()
            completed.append(name)
        except (SourceUnavailable, ValueError) as error:
            failures.append(name + ": " + str(error))
        checkpoint()
    page["capture_errors"] = failures
    return failures
