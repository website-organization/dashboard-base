def panorama_scene_groups(source):
    groups = {}
    for page in source["pages"]:
        for tour in page.get("panoramas", []):
            for scene in tour["scenes"]:
                key = tuple(scene["faces"])
                if len(key) == len(set(key)) == 6 and isinstance(scene.get("url"), str) and scene["url"]:
                    groups.setdefault(key, {"url": scene["url"], "faces": list(key), "size": scene["face_size"], "scale": scene["tile_scale"]})
    return list(groups.values())
