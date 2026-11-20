import hashlib

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.database import database
from app.models import WebsiteOriginalView
from app.rebuild_original_execution import original_execution_metadata
from app.rebuild_prepared_visuals import prepared_visual_inputs
from app.source_function_inventory import inventory_digest
from app.source_panorama_observations import validate_original_panorama_observation


def validate_rebuild_visual_arguments(context, images):
    expected = [*context.get("visual_evidence", []), *context.get("prepared_visual_evidence", [])]
    if len(expected) != len(images):
        raise ValueError("Nachbauplanung benötigt genau die ausgewiesenen eigenen Originalbildreferenzen")
    for entry, content in zip(expected, images, strict=True):
        if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("Nachbauplanung erhielt andere Originalbildbytes als ihre gesicherten Eingaben")


def rebuild_visual_metadata(review, build_id):
    digest = inventory_digest(review["source"])
    rows = database.session.scalars(
        select(WebsiteOriginalView)
        .where(WebsiteOriginalView.build_id == build_id, WebsiteOriginalView.source_sha256 == digest)
        .options(defer(WebsiteOriginalView.screenshot))
        .order_by(WebsiteOriginalView.page_index, WebsiteOriginalView.width.desc())
    ).all()
    result = {}
    for index in range(len(review["source"]["pages"])):
        selected = [row for row in rows if row.page_index == index]
        summary = review["original_audit"]["pages"][str(index)]
        if [row.width for row in selected] != [1440, 390] or inventory_digest([row.proof for row in selected]) != summary["evidence_sha256"]:
            raise ValueError("Nachbauplan benötigt die aktuellen vollständigen Originalansichten")
        result[str(index)] = []
        for row in selected:
            image = row.proof["view"]["screenshot"]
            if row.screenshot_sha256 != image["sha256"] or row.proof["audit_id"] != summary["capture_id"]:
                raise ValueError("Nachbauplan besitzt widersprüchliche Originalbildnachweise")
            observation = row.proof["view"].get("panorama")
            if review["source"]["pages"][index].get("panoramas") or observation is not None:
                validate_original_panorama_observation(observation, row.width)
            result[str(index)].append(
                {
                    "width": row.width,
                    "sha256": row.screenshot_sha256,
                    "bytes": image["bytes"],
                    **original_execution_metadata(row.proof),
                    **({"panorama": observation} if observation is not None else {}),
                }
            )
    return result


def rebuild_visual_inputs(build_id, context):
    expected = context.get("visual_evidence", [])
    if context["page_index"] is None:
        if expected or context.get("prepared_visual_evidence"):
            raise ValueError("Globale Nachbauplanung darf keine beliebigen Seitenbilder zugeordnet bekommen")
        return []
    if [entry["width"] for entry in expected] != [1440, 390]:
        raise ValueError("Nachbauplanung benötigt die gesicherte Desktop- und Mobilansicht ihrer eigenen Originalseite")
    images = []
    for entry in expected:
        row = database.session.scalar(
            select(WebsiteOriginalView).where(
                WebsiteOriginalView.build_id == build_id,
                WebsiteOriginalView.source_sha256 == context["source_sha256"],
                WebsiteOriginalView.page_index == context["page_index"],
                WebsiteOriginalView.width == entry["width"],
            )
        )
        if row is None or not 0 < len(row.screenshot) <= 1048576:
            raise ValueError("Gesicherte Originalansicht des Nachbauplans fehlt")
        if len(row.screenshot) != entry["bytes"] or hashlib.sha256(row.screenshot).hexdigest() != entry["sha256"]:
            raise ValueError("Gesicherte Originalansicht wurde nach ihrer Nachbauzuordnung verändert")
        if entry.get("archive_execution") != original_execution_metadata(row.proof).get("archive_execution"):
            raise ValueError("Originalausführungsbefunde wurden seit ihrer Nachbauzuordnung verändert")
        images.append(row.screenshot)
    return [*images, *prepared_visual_inputs(build_id, context)]
