from app.source_maps import map_route_urls
from app.source_panorama_attribution import bound_panorama_player_information, panorama_information_links


def original_link_targets(source):
    values = {link["url"] for page in source["pages"] for link in page["links"]} | map_route_urls(source)
    for page in source["pages"]:
        for tour in page.get("panoramas", []):
            information = bound_panorama_player_information(source, page, tour)
            values.update(entry["url"] for entry in panorama_information_links(information))
    return values
