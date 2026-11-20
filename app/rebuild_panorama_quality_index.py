def panorama_quality_index(materials):
    media = materials.get("media", [])
    by_path = {entry["path"]: (index, entry) for index, entry in enumerate(media)}
    rows = []
    for overview in materials.get("prepared_visuals", []):
        if overview.get("kind") != "PANORAMA_OVERVIEW":
            continue
        for member in overview["members"]:
            index, entry = by_path[member["path"]]
            evidence = entry.get("panorama_quality_assessment")
            if not isinstance(evidence, dict):
                raise ValueError("Nachbauplanung benötigt einen eigenen vollständigen Schärfenachweis für jede Panorama-Richtung")
            projection = evidence.get("projection", {})
            if (
                projection.get("output_sha256") != member["sha256"]
                or entry.get("source_sha256") != member["source_sha256"]
                or projection.get("output_size") != [member["width"], member["height"]]
                or projection.get("output_face_degrees") != 90
                or projection.get("renderer_tile_scale") != 1
                or evidence.get("output_quality", {}).get("decision") != "KEEP"
                or evidence.get("receipt") != entry.get("panorama_quality")
            ):
                raise ValueError("Panorama-Qualitätsindex widerspricht dem gebundenen vollständigen Einzelbildnachweis")
            rows.append(
                {
                    "page": overview["page_index"],
                    "tour": member["tour"],
                    "scene": member["scene"],
                    "face": member["face"],
                    "path": member["path"],
                    "url": member["url"],
                    "original_sha256": member["source_sha256"],
                    "output_sha256": member["sha256"],
                    "size": projection["output_size"],
                    "output_quality": evidence["output_quality"],
                    "output_face_degrees": projection["output_face_degrees"],
                    "renderer_tile_scale": projection["renderer_tile_scale"],
                    "evidence_path": ["prepared_materials", "media", index, "panorama_quality_assessment"],
                }
            )
    expected = {entry["path"] for entry in media if entry.get("quality") == "ORIGINAL_PROJECTION"}
    if {row["path"] for row in rows} != expected:
        raise ValueError("Panorama-Qualitätsindex lässt vorbereitete Originalflächen oder deren Einzelbildnachweise aus")
    return rows
