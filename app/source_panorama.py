import time

from app.source_http import SourceUnavailable, fetch_public
from app.source_panorama_attribution import panorama_player_information
from app.source_panorama_config import panorama_configuration
from app.source_panorama_references import panorama_address, panorama_config_address, panorama_script_calls, panorama_skin_images

implementation_messages = {
    "This content requires HTML5/CSS3, WebGL, or Adobe Flash Player Version 9 or higher.",
    "Please enable Javascript!",
}


def collect_panorama(page, deadline, scripts, cache):
    calls = panorama_script_calls(page, scripts)
    roots = list(dict.fromkeys(panorama_config_address(page["url"], call["value"]) for call in calls if call["operation"] == "readConfigUrl"))
    if not roots:
        return
    if None in roots or len(roots) > 4:
        raise SourceUnavailable("Original-Panorama benötigt eindeutig begrenzte Startkonfigurationen")
    tours = []
    for initial in roots:
        navigation = []
        for call in calls:
            if call["operation"] == "readConfigUrl":
                continue
            scene = panorama_config_address(initial, call["value"])
            navigation.append({"label": call["label"], "scene": scene, "url": None if scene else panorama_address(initial, call["value"], False)})
        pending = list(dict.fromkeys([initial, *(entry["scene"] for entry in navigation if entry["scene"])]))
        scenes = {}
        while pending:
            url = pending.pop(0)
            if url in scenes:
                continue
            if len(cache) >= 64 and url not in cache or time.monotonic() >= deadline:
                raise SourceUnavailable("Panorama-Rundgang überschreitet Anzahl oder Einlesezeit")
            if url not in cache:
                final, _, content = fetch_public(url, maximum_bytes=131072, timeout=min(15, deadline - time.monotonic()))
                panorama_address(initial, final)
                cache[url] = panorama_configuration(final, content)
            scene = cache[url]
            scenes[url] = scene
            pending.extend(entry["scene"] for entry in scene["hotspots"] if entry["scene"] and entry["scene"] not in scenes)
        titles = {entry["scene"]: entry["attributes"].get("title", "") for scene in scenes.values() for entry in scene["hotspots"] if entry["scene"]}
        for entry in navigation:
            if titles.get(entry["scene"]):
                entry["label"] = titles[entry["scene"]]
        labels = {entry["scene"]: entry["label"] for entry in navigation if entry["scene"]}
        for scene in scenes.values():
            scene["label"] = scene["userdata"].get("title") or titles.get(scene["url"]) or labels.get(scene["url"], "")
        tours.append(
            {
                "initial": initial,
                "scenes": list(scenes.values()),
                "navigation": navigation,
                "player_information": panorama_player_information(page, scripts),
            }
        )
    page["panoramas"] = tours
    fallback = [value for value in page["text"] if value in implementation_messages]
    if fallback:
        page["implementation_text"] = fallback
        page["text"] = [value for value in page["text"] if value not in implementation_messages]
    skin_images = panorama_skin_images(page, scripts)
    media = {entry["url"] for entry in page["media"]}
    links = {entry["url"] for entry in page["links"]}
    for image in skin_images:
        url = image["url"]
        if url not in media:
            page["media"].append({"url": url, "kind": "panorama-content" if image["informative"] else "panorama-ui", "alt": image["label"]})
            media.add(url)
    for tour in tours:
        tour["skin_images"] = skin_images
        for scene in tour["scenes"]:
            for url in scene["faces"]:
                if url not in media:
                    page["media"].append({"url": url, "kind": "panorama-face", "alt": ""})
                    media.add(url)
        for entry in tour["navigation"]:
            if entry["url"] and entry["url"] not in links:
                page["links"].append(
                    {"url": entry["url"], "text": entry["label"], "absolute": True, "runtime": {"kind": "PANORAMA", "initial": tour["initial"]}}
                )
                links.add(entry["url"])
