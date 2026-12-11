from app.website_design_image_identity import design_image_assignments


def preserve_design_media(design, elements, catalogue, source=None):
    assignments = design_image_assignments(design, catalogue, source or {})
    for element in elements:
        positions = assignments.get(element["id"], [])
        if not positions or any(position.get("treatment") != "PRESERVE" for position in positions):
            continue
        placements = []
        for position in positions:
            for page in position.get("page_ids", []):
                placement = {
                    "page_id": page,
                    "location": position.get("placement", "Gemäß Design"),
                    "display_size": position["instruction"],
                    "crop": None,
                    "improvement": None,
                }
                if placement not in placements:
                    placements.append(placement)
        if not placements:
            continue
        element.update(
            necessity="REQUIRED" if element.get("necessity") == "REQUIRED" else "USEFUL",
            treatment="PRESERVE",
            reason="Ausdrückliche Erhaltungsvorgabe des Designs: " + " ".join(position["instruction"] for position in positions),
            replacement=None,
            execution_target=None,
            media_work=None,
            placements=placements,
        )
