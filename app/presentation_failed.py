from io import BytesIO

from PIL import Image

from app.database import database
from app.models import WebsiteBuild
from app.panorama_snapshot import read_browser_snapshot_content
from app.presentation_context import original_presentation_context, presentation_paths
from app.presentation_proof import presentation_view
from app.presentation_received import presentation_identifier
from app.presentation_storage import store_presentation_image
from app.source_function_inventory import inventory_digest


def retain_failed_presentation(proof, current, build_id, plan, inventory, page, checked_at):
    if proof["source_sha256"] != inventory["source_sha256"] or proof["plan_sha256"] != inventory_digest(plan):
        raise ValueError("Fehlgeschlagene Zielaufnahmen gehören zu einer anderen Originalquelle oder einem anderen Prüfplan")
    views = proof["views"]
    if not isinstance(views, list) or len(views) > 2:
        raise ValueError("Fehlgeschlagene Zielaufnahmen benötigen begrenzte eigene Browseransichten")
    if not any(isinstance(view, dict) and view.get("presentation") for view in views):
        return
    build = database.session.get(WebsiteBuild, build_id)
    paths = presentation_paths(build.review, page)
    if paths is None:
        raise ValueError("Fehlgeschlagene Zielaufnahmen besitzen keinen eigenen Darstellungsauftrag")
    capture = {**current, "id": presentation_identifier(current["id"])}
    widths, retained = set(), []
    for view in views:
        if not isinstance(view, dict):
            raise ValueError("Fehlgeschlagene Zielaufnahme besitzt keine eindeutige Browseransicht")
        width = view.get("width")
        if type(width) is not int or width not in {1440, 390} or width in widths:
            raise ValueError("Fehlgeschlagene Zielaufnahmen enthalten fremde oder doppelte Ansichten")
        widths.add(width)
        targets = view.get("presentation", [])
        if not targets:
            continue
        own = [target.get("path") for target in targets if isinstance(target, dict)]
        if not own or any(path not in paths for path in own):
            raise ValueError("Fehlgeschlagene Zielaufnahme gehört nicht zur eigenen Originalseite")
        for target in presentation_view(targets, own, allow_partial=True):
            if "review" in target:
                raise ValueError("Browser darf fehlgeschlagene Zielaufnahmen nicht selbst freigeben")
            bounded = {
                **target,
                "tiles": [{"top": tile["top"], "image": {key: tile["image"][key] for key in ["sha256", "bytes"]}} for tile in target["tiles"]],
            }
            context, _ = original_presentation_context(build, page, width, bounded)
            for tile in target["tiles"]:
                if len(retained) >= 256:
                    raise ValueError("Fehlgeschlagene Zielaufnahmen überschreiten den eigenen Bildumfang")
                content = read_browser_snapshot_content(capture, width, tile["image"], checked_at)
                with Image.open(BytesIO(content)) as image:
                    if image.size != (width, target["viewport_height"]):
                        raise ValueError("Fehlgeschlagene Zielaufnahme besitzt nicht ihre tatsächliche angeforderte Messfläche")
                retained.append(store_presentation_image(build, context, tile, content))
    if retained:
        failure = {
            "request_id": current["id"],
            "source_page": page["source_page"],
            "proof_sha256": inventory_digest(proof),
            "error": proof["error"],
            "captures": retained,
            "checked_at": checked_at.isoformat(),
        }
        prior = [value for value in build.review.get("failed_presentations", []) if value["request_id"] != current["id"]]
        build.review = {**build.review, "failed_presentations": [*prior, failure][-10:]}
        database.session.commit()
