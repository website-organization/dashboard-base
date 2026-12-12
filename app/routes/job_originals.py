from io import BytesIO

from flask import Blueprint, abort, jsonify, request, send_file
from PIL import Image

from app.access import require_role
from app.job_media_preparation import media_preparation_image
from app.original_evidence import original_evidence_detail, original_evidence_image, original_evidence_page
from app.pagination import requested_page
from app.presentation_evidence import presentation_evidence_image, presentation_evidence_page
from app.website_view_evidence import view_image

job_originals = Blueprint("job_originals", __name__, url_prefix="/api/jobs")


@job_originals.get("/website-builds/<int:build_id>/inspection/<int:round>/<name>")
@require_role("ADMIN")
def inspection_image(build_id, round, name):
    return send_file(BytesIO(view_image(build_id, round, name)), mimetype="image/jpeg", etag=False)


@job_originals.get("/<int:job_id>/originals")
@require_role("ADMIN")
def original_pages(job_id):
    page, size = requested_page()
    return jsonify(original_evidence_page(job_id, page, size))


@job_originals.get("/<int:job_id>/originals/<int:page_index>")
@require_role("ADMIN")
def original_page(job_id, page_index):
    return jsonify(original_evidence_detail(job_id, page_index))


@job_originals.get("/<int:job_id>/originals/<int:page_index>/<int:width>.jpg")
@require_role("ADMIN")
def original_image(job_id, page_index, width):
    return send_file(BytesIO(original_evidence_image(job_id, page_index, width)), mimetype="image/jpeg", etag=False)


@job_originals.get("/<int:job_id>/originals/<int:page_index>/presentations")
@require_role("ADMIN")
def presentation_pages(job_id, page_index):
    page, size = requested_page()
    return jsonify(presentation_evidence_page(job_id, page_index, page, size))


@job_originals.get("/<int:job_id>/originals/<int:page_index>/presentations/<capture_sha256>.jpg")
@require_role("ADMIN")
def presentation_image(job_id, page_index, capture_sha256):
    return send_file(BytesIO(presentation_evidence_image(job_id, page_index, capture_sha256)), mimetype="image/jpeg", etag=False)


@job_originals.get("/website-builds/<int:build_id>/media/<medium_id>/<variant>")
@require_role("ADMIN")
def prepared_media_image(build_id, medium_id, variant):
    thumbnail = request.args.get("thumbnail", "false")
    if thumbnail not in {"true", "false"}:
        abort(400, "Ungültige Bildvorschau")
    content, kind = media_preparation_image(build_id, medium_id, variant)
    if thumbnail == "true" and kind != "image/svg+xml":
        with Image.open(BytesIO(content)) as image:
            image.thumbnail((128, 96))
            output = BytesIO()
            image.convert("RGBA").save(output, format="PNG")
        content, kind = output.getvalue(), "image/png"
    return send_file(BytesIO(content), mimetype=kind, etag=False)
