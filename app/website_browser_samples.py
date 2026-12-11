from collections import defaultdict


def browser_image_groups(proof):
    for view in proof["views"]:
        observations = {}

        def remember(image, viewport, observation, observations=observations):
            key = image["sha256"], viewport["width"], viewport["height"]
            entry = observations.setdefault(key, {"image": image, "viewport": viewport, "observations": []})
            entry["observations"].append(observation)

        presentation = view["presentation"]
        if presentation:
            layout = presentation.get("layout_width")
            height = presentation["height"]
            if type(height) is not int or height < 1:
                raise ValueError("Seitenbilder benötigen die positive gemessene Dokumenthöhe")
            viewport_height = presentation["viewport_height"]
            if layout is not None and not (
                presentation.get("sampled") is True and type(layout) is int and layout > 0 and type(viewport_height) is int and viewport_height > 0
            ):
                raise ValueError("Abweichendes Seitenlayout benötigt eine gemessene Ansichtsgröße und eine Stichprobenaufnahme")
            if (layout is None and viewport_height != 1000) or presentation["path"] != proof["path"]:
                raise ValueError("Seitenbilder gehören nicht zur tatsächlichen Vorschauansicht")
            reached = 0
            coverage = min(viewport_height, height) if presentation.get("sampled") else viewport_height
            for tile in presentation["tiles"]:
                top = tile["top"]
                if type(top) is not int or not 0 <= top <= reached or top + coverage > height:
                    raise ValueError("Seitenbilder enthalten fehlende oder widersprüchliche Ausschnitte")
                reached = max(reached, top + coverage)
            sampled = presentation.get("sampled", False)
            if type(sampled) is not bool or sampled and (len(presentation["tiles"]) != 1 or presentation["tiles"][0]["top"] != 0):
                raise ValueError("Stichprobenaufnahme benötigt ihren ausdrücklich begrenzten Übersichtsbereich")
            if reached != height and not sampled:
                raise ValueError("Seitenbilder zeigen nicht die vollständige aktuelle Vorschauseite")
            for tile in presentation["tiles"]:
                remember(tile["image"], {"width": view["width"], "height": 1000}, {"top": tile["top"], "page_height": height, "sampled": sampled})
        for entry in view["cases"]:
            for gesture in entry.get("gestures", []):
                for moment in ("before", "after"):
                    remember(gesture[moment], gesture["viewport"], {"case_id": entry["result"]["id"], "gesture": gesture, "moment": moment})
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
