def panorama_runtime_link(page, link):
    runtime = link.get("runtime")
    if runtime is None:
        return False
    if not isinstance(runtime, dict) or set(runtime) != {"kind", "initial"} or runtime["kind"] != "PANORAMA":
        raise ValueError("Dynamischer Originalverweis benötigt seinen ursprünglichen Rundgang")
    for tour in page.get("panoramas", []):
        if tour["initial"] != runtime["initial"]:
            continue
        for entry in tour["navigation"]:
            if entry.get("scene") is None and entry.get("url") == link["url"] and entry["label"] == link["text"]:
                return True
    raise ValueError("Dynamischer Originalverweis passt nicht zur tatsächlich erfassten Rundgangsnavigation")
