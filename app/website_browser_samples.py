from collections import defaultdict


def browser_image_groups(proof):
    for view in proof["views"]:
        observations = {}

        def remember(image, viewport, observation):
            key = image["sha256"], viewport["width"], viewport["height"]
            entry = observations.setdefault(key, {"image": image, "viewport": viewport, "observations": []})
            entry["observations"].append(observation)

        presentation = view["presentation"]
        if presentation:
            if presentation["viewport_height"] != 1000 or presentation["path"] != proof["path"]:
                raise ValueError("Seitenbilder gehören nicht zur tatsächlichen Vorschauansicht")
            height, reached = presentation["height"], 0
            for tile in presentation["tiles"]:
                top = tile["top"]
                if type(top) is not int or not 0 <= top <= reached or top + 1000 > height:
                    raise ValueError("Seitenbilder enthalten fehlende oder widersprüchliche Ausschnitte")
                reached = max(reached, top + 1000)
            if reached != height:
                raise ValueError("Seitenbilder zeigen nicht die vollständige aktuelle Vorschauseite")
            for tile in presentation["tiles"]:
                remember(tile["image"], {"width": view["width"], "height": 1000}, {"top": tile["top"], "page_height": height})
        for entry in view["cases"]:
            if entry["image"]:
                viewport = entry["viewport"] or {"width": view["width"], "height": 1000}
                remember(entry["image"], viewport, {"case": entry["result"], "text": entry["text"]})
        groups = defaultdict(list)
        for entry in observations.values():
            groups[(entry["viewport"]["width"], entry["viewport"]["height"])].append(entry)
        for (width, height), entries in groups.items():
            for start in range(0, len(entries), 8):
                batch = entries[start : start + 8]
                observed = {
                    "width": view["width"],
                    "viewport": {"width": width, "height": height},
                    "sample": True,
                    "images": [{"image": index, "observations": entry["observations"]} for index, entry in enumerate(batch)],
                }
                yield observed, [entry["image"] for entry in batch]
