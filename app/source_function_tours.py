from app.function_contract_cache import cached_function_contracts
from app.function_contract_failure import contract_failure
from app.function_tour_protocol import requested_function_tours
from app.rebuild_generation_plan import rebuild_generation_plan
from app.source_function_inventory import inventory_digest
from app.source_panorama_attribution import bound_panorama_player_information, panorama_information_links
from app.source_panorama_hotspot_images import panorama_hotspot_images
from app.source_panorama_loading import panorama_loading_requirement
from app.source_panorama_localization import approved_panorama_loading, panorama_loading_localizations
from app.source_panorama_static import prepared_panorama_copyrights


def source_function_tours(review, plan, page, findings=None):
    cached = cached_function_contracts(review, plan, page, "tours")
    if cached is not None:
        return cached
    library = {url: entry for entry in review.get("media_library", []) for url in [entry["url"], *entry.get("source_urls", [])]}
    result = []
    for identifier, selected in requested_function_tours(plan, page).items():
        try:
            source = selected["source"]
            if not 1 <= len(source["scenes"]) <= 64:
                raise ValueError("Originalrundgang besitzt keine begrenzte vollständige Szenenmenge")
            original_pages = review.get("source", {}).get("pages", [])
            original_page = original_pages[page["source_page"]] if original_pages else {"url": source["initial"], "scripts": []}
            appearances = panorama_hotspot_images(review.get("source", {}), original_page, source, library)
            scenes = []
            for scene in source["scenes"]:
                if scene.get("unsupported_nodes") or any(not hotspot["scene"] for hotspot in scene["hotspots"]):
                    raise ValueError("Originalrundgang enthält noch nicht übernommene Aktionen")
                faces = [library.get(url) for url in scene["faces"]]
                if len(faces) != 6 or any(not face or face.get("quality") != "ORIGINAL_PROJECTION" or not face.get("sha256") for face in faces):
                    raise ValueError("Originalrundgang benötigt sechs eindeutig vorbereitete und gebundene Bildflächen")
                scenes.append(
                    {
                        **{key: scene[key] for key in ["url", "camera", "fov_mode", "control", "autorotate"]},
                        "faces": [face["sha256"] for face in faces],
                        "hotspots": [
                            {
                                **{key: hotspot[key] for key in ["pan", "tilt", "scene"]},
                                "appearance": {key: image[key] for key in ["sha256", "width", "height"]}
                                if (image := appearances.get(hotspot.get("attributes", {}).get("skinid")))
                                else None,
                            }
                            for hotspot in scene["hotspots"]
                        ],
                    }
                )
            texts, images = [], []
            for original in source.get("skin_images", []):
                if not original.get("informative"):
                    continue
                entry = library.get(original["url"])
                facts = entry.get("source_information") if entry else None
                if not facts or facts["uncertain"]:
                    raise ValueError("Rundgangsinformationen sind noch nicht unabhängig und vollständig übernommen")
                if facts["kind"] in {"TEXT_GRAPHIC", "VISUAL_CONTENT"}:
                    texts.extend(facts["texts"])
                if facts["kind"] == "VISUAL_CONTENT":
                    images.append(entry["sha256"])
            provenance = bound_panorama_player_information(review.get("source", {}), original_page, source)
            texts.extend(entry["text"] for entry in provenance)
            texts.extend(entry["text"] for entry in prepared_panorama_copyrights(review, page["source_page"]))
            contract = {
                "id": identifier,
                "case_id": selected["case_id"],
                "source_sha256": inventory_digest(source),
                "initial": source["initial"],
                "scenes": scenes,
                "navigation": source["navigation"],
                "provenance": {"texts": [entry["text"] for entry in provenance], "links": panorama_information_links(provenance)},
                "information": {
                    "texts": list(dict.fromkeys(texts)),
                    "images": list(dict.fromkeys(images)),
                    "links": panorama_information_links(provenance),
                },
            }
            if loading := panorama_loading_requirement(original_page):
                localizations = panorama_loading_localizations(review["source"], page["source_page"])
                if localization := next((entry for entry in localizations if entry["id"] == identifier), None):
                    loading = approved_panorama_loading(loading, localization, rebuild_generation_plan(review, page["source_page"]))
                contract["loading"] = loading
            result.append({**contract, "contract_sha256": inventory_digest(contract)})
        except (ValueError, KeyError, TypeError, OSError) as error:
            contract_failure(findings, page, "tours", identifier, error)

    return result
