from urllib.parse import urldefrag

from app.agent_media import source_media_urls
from app.source_capture_archive import capture_count_limit
from app.source_download_urls import source_download_urls
from app.source_function_inventory import inventory_digest
from app.source_image_recovery import declared_image_recoveries
from app.source_linked_images import linked_source_images
from app.source_runtime_resources import original_runtime_positions
from app.source_umap_backup import umap_backup_address


def original_resource_index(source, observations=None, additional_urls=()):
    resources = {}
    runtime = list(original_runtime_positions(source, observations or []))
    for index, page in enumerate(source["pages"]):
        positions = [("document", position, url) for position, url in enumerate(dict.fromkeys([page["url"], *page.get("aliases", [])]))]
        positions.extend(("media", position, entry["url"]) for position, entry in enumerate(page.get("media", [])))
        positions.extend(
            ("linked_image", position, url)
            for position, url in enumerate(linked_source_images({"pages": [page]}, [entry["url"] for entry in page.get("media", [])]))
        )
        positions.extend(("media_candidate", position, url) for position, url in enumerate(sorted(source_media_urls({"pages": [page]}))))
        recoveries = declared_image_recoveries({"pages": [page]})
        positions.extend(("image_recovery", original, entry["url"]) for original, entry in recoveries.items())
        if index == 0:
            positions.extend(("requested_media", position, url) for position, url in enumerate(additional_urls))
        positions.extend(("script", position, entry["url"]) for position, entry in enumerate(page.get("scripts", [])) if entry.get("url"))
        positions.extend(
            ("catalog", {"state": state["id"], "position": position}, entry["url"])
            for state in page.get("catalog_states", [])
            for position, entry in enumerate(state["media"])
        )
        positions.extend(("download", position, url) for position, url in enumerate(source_download_urls({"pages": [page]})))
        positions.extend((kind, position, address) for page_index, kind, position, address in runtime if page_index == index)
        for map_index, value in enumerate(page.get("embedded_maps", [])):
            backup = value.get("backup", {}).get("url") or umap_backup_address(value)
            if backup:
                positions.append(("map_backup", {"map": map_index, "control": value["control"]}, backup))
            positions.append(("embedded_map", {"map": map_index, "control": value["control"]}, value["url"]))
            positions.extend(("map_layer", {"map": map_index, "layer": index}, layer["url"]) for index, layer in enumerate(value["layers"]))
        positions.extend(
            ("map_asset", {"asset": position, "map": entry["map"], "source_path": entry["source_path"]}, entry["url"])
            for position, entry in enumerate(page.get("embedded_map_assets", []))
            if entry["kind"] in {"MEDIA", "FRAME", "DOWNLOAD"}
        )
        for tour_index, tour in enumerate(page.get("panoramas", [])):
            positions.extend(
                ("panorama_skin", {"tour": tour_index, "image": position}, entry["url"]) for position, entry in enumerate(tour["skin_images"])
            )
            for scene_index, scene in enumerate(tour["scenes"]):
                location = {"tour": tour_index, "scene": scene_index}
                positions.append(("panorama_scene", location, scene["url"]))
                positions.extend(("panorama_face", {**location, "face": position}, url) for position, url in enumerate(scene["faces"]))
                for input_index, value in enumerate(scene["inputs"]):
                    positions.extend(
                        ("panorama_input", {**location, "input": input_index, "face": position}, url) for position, url in enumerate(value["faces"])
                    )
        for kind, position, address in positions:
            if not isinstance(address, str) or not 1 <= len(address) <= 4096:
                raise ValueError("Originaldatei besitzt keine begrenzte erfasste Quelladresse")
            url = urldefrag(address)[0]
            resource = resources.setdefault(url, {"id": "resource-" + inventory_digest({"url": url}), "url": url, "references": {}})
            group = resource["references"].setdefault(str(index), {})
            group.setdefault(kind, []).append(position)
            if len(resources) > capture_count_limit:
                raise ValueError("Originaldateiverzeichnis überschreitet seine begrenzte Ressourcenmenge")
    return [resources[url] for url in sorted(resources)]
