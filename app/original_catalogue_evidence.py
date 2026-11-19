from flask import abort

from app.original_catalogue_storage import load_original_catalogue


def original_catalogue_evidence(build, page_index):
    if not build.review.get("original_catalogue"):
        return {"catalogue": None, "positions": []}
    try:
        catalogue = load_original_catalogue(build.review, build.id)
    except (ValueError, TypeError, KeyError) as error:
        abort(409, "Originalpositionsbestand ist nicht mehr aktuell: " + str(error))
    positions, global_positions = [], []
    for item in catalogue["items"]:
        origins = [entry for entry in item["origins"] if entry["page"] == page_index]
        if origins:
            positions.append({**item, "origins": origins})
        global_origins = [entry for entry in item["origins"] if entry["page"] is None]
        if global_origins:
            global_positions.append({**item, "origins": global_origins})
    return {"catalogue": {**build.review["original_catalogue"], "global_positions": global_positions}, "positions": positions}
