from app.agent_files import website_text
from app.prepared_text_cache import canonical_prepared_files
from app.source_panorama_bindings import panorama_binding_files
from app.source_panorama_static import panorama_copyrights


def validate_prepared_panorama_bindings(review, workspace, catalogue):
    if not any(page.get("panoramas") for page in review["source"]["pages"]):
        return
    static = panorama_copyrights(review["source"], catalogue)
    files, bindings = panorama_binding_files(review["source"], review.get("media_library", []), static["pages"])
    files = canonical_prepared_files(review, files)
    if review.get("panorama_bindings") != bindings or review.get("panorama_static_information") != static:
        raise ValueError("Nachbauplanung benötigt die aus den aktuellen Originalbildern vorbereiteten Rundgangsmodule")
    for name, content in files.items():
        path = workspace.site / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != website_text(content):
            raise ValueError("Vorbereiteter Rundgang stimmt nicht mit den aktuellen Originalbildern und ihrem Nachbauplan überein")
