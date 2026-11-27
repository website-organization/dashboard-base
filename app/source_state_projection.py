def mark_conditional_original_information(catalogue, projection):
    initial, conditional = set(), set()
    initial_texts, conditional_texts = {}, {}
    for item in catalogue["items"]:
        if item["kind"] == "TEXT":
            for origin in item["origins"]:
                if origin.get("collection") == "rendered" and origin.get("field") == "texts":
                    target = conditional_texts if "state" in origin else initial_texts
                    target.setdefault(str(origin["page"]), set()).add(item["source"])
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
    projection["runtime_texts"] = {page: sorted(texts - initial_texts.get(page, set())) for page, texts in conditional_texts.items()}
    projection["conditional_media"] = {
        page: sorted(url for index, url in conditional - initial if index == int(page)) for page in projection["pages"]
    }
    return projection


def projected_original_media(value, page):
    media = value["source"]
    hidden = value.get("initially_hidden_pages", [])
    if not isinstance(hidden, list) or any(type(index) is not int or index < 0 for index in hidden) or len(hidden) != len(set(hidden)):
        raise ValueError("Gerenderte Zustandsbilder benötigen eindeutige tatsächliche ursprüngliche Seiten")
    return {"url": media["url"], "alt": media["alt"], "kind": "img", **({"initially_hidden": True} if page in hidden else {})}
