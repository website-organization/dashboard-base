from app.function_tour_protocol import requested_function_tours
from app.source_function_inventory import inventory_digest


def source_function_tours(review, plan, page):
    library = {url: entry for entry in review.get("media_library", []) for url in [entry["url"], *entry.get("source_urls", [])]}
    result = []
    for identifier, selected in requested_function_tours(plan, page).items():
        source = selected["source"]
        if not 1 <= len(source["scenes"]) <= 64:
            raise ValueError("Originalrundgang besitzt keine begrenzte vollständige Szenenmenge")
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
                    "hotspots": [{key: hotspot[key] for key in ["pan", "tilt", "scene"]} for hotspot in scene["hotspots"]],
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
        contract = {
            "id": identifier,
            "case_id": selected["case_id"],
            "source_sha256": inventory_digest(source),
            "initial": source["initial"],
            "scenes": scenes,
            "navigation": source["navigation"],
            "information": {"texts": list(dict.fromkeys(texts)), "images": list(dict.fromkeys(images))},
        }
        result.append({**contract, "contract_sha256": inventory_digest(contract)})
    return result
