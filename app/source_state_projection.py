def mark_conditional_original_media(catalogue, projection):
    initial, conditional = set(), set()
    for item in catalogue["items"]:
        if item["kind"] != "RENDERED_MEDIA":
            continue
        media = item["source"]
        if any(type(media.get(key)) is not int or media[key] <= 0 for key in ["width", "height"]):
            continue
        for origin in item["origins"]:
            if origin.get("collection") != "rendered" or origin.get("field") != "media":
                continue
            target = conditional if "state" in origin else initial
            target.add((origin["page"], media["url"]))
    for page, fields in projection["pages"].items():
        for identifier in fields["media"]:
            value = projection["values"][identifier]
            identity = int(page), value["source"]["url"]
            if identity in conditional and identity not in initial:
                value.setdefault("initially_hidden_pages", []).append(int(page))
    return projection


def projected_original_media(value, page):
    media = value["source"]
    hidden = value.get("initially_hidden_pages", [])
    if not isinstance(hidden, list) or any(type(index) is not int or index < 0 for index in hidden) or len(hidden) != len(set(hidden)):
        raise ValueError("Gerenderte Zustandsbilder benötigen eindeutige tatsächliche ursprüngliche Seiten")
    return {"url": media["url"], "alt": media["alt"], "kind": "img", **({"initially_hidden": True} if page in hidden else {})}
