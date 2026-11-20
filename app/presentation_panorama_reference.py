from app.presentation_panorama_paths import panorama_presentation_paths
from app.source_function_inventory import inventory_digest
from app.source_panorama_attribution import bound_panorama_player_information
from app.source_panorama_bindings import panorama_binding_files
from app.source_panorama_information import panorama_information_data
from app.source_panorama_static import prepared_panorama_copyrights


def panorama_presentation_reference(review, page, path):
    paths = panorama_presentation_paths(review, page)
    if not paths or path not in [page["path"], *paths]:
        return None
    source = review["source"]
    original = source["pages"][page["source_page"]]
    copyrights = {str(index): prepared_panorama_copyrights(review, index) for index, item in enumerate(source["pages"]) if item.get("panoramas")}
    _, bindings = panorama_binding_files(source, review["media_library"], copyrights)
    if bindings != review["panorama_bindings"]:
        raise ValueError("Visuelle Rundgangsinformation benötigt ihre unveränderte eigene Original- und Medienzuordnung")
    if path == page["path"]:
        return {
            "kind": "PANORAMA_VIEW",
            "tours": [
                {
                    "source_tour_sha256": inventory_digest(tour),
                    "initial": tour["initial"],
                    "scene_order": [{"url": scene["url"], "label": scene.get("label", "")} for scene in tour["scenes"]],
                    "menu_order": tour["navigation"],
                }
                for tour in original["panoramas"]
            ],
            "comparison_scope": (
                "Scene storage order and visible menu order are separate sequences from the actual original. "
                "A plan requirement to preserve scene order does not change the separately captured original menu order. "
                "Compare the actual visible navigation with menu_order; all source tasks and plan requirements still apply."
            ),
        }
    tour = original["panoramas"][paths.index(path)]
    library = {url: entry for entry in review["media_library"] for url in [entry["url"], *entry.get("source_urls", [])]}
    information = panorama_information_data(
        tour, library, bound_panorama_player_information(source, original, tour), copyrights[str(page["source_page"])], original
    )
    return {
        "kind": "PANORAMA_INFORMATION",
        "original_page": original["url"],
        "source_tour_sha256": inventory_digest(tour),
        "information": {key: information[key] for key in ["texts", "images", "links", "navigation"]},
        "comparison_scope": (
            "The target is the separate accessible information page of this original panorama, not another room view. "
            "The original screenshot shows the room; original information is bound separately here from its actual source. "
            "Compare complete readable original information, media and links with the approved information-page plan; "
            "the panorama itself and its interactions are assessed on their own target. All quality criteria still apply."
        ),
    }
