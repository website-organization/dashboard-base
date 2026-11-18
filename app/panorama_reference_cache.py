import hashlib
import re
from io import BytesIO

from PIL import Image
from sqlalchemy import func, select

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality

panorama_reference_policy = 1005


def original_panorama_record(customer_id, digest, size):
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        return None
    record = database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_reference_policy))
    if record is None or record.assessment != {"kind": "PANORAMA_ORIGINAL", "size": size}:
        return None
    if record.content is None or record.sha256 != digest or hashlib.sha256(record.content).hexdigest() != digest:
        return None
    return record


def preserve_original_panorama(progress, customer_id, metadata, content, size):
    digest = metadata["source_sha256"]
    if not content or hashlib.sha256(content).hexdigest() != digest:
        raise MediaUnavailable("Unveränderte originale Panoramareferenz fehlt")
    with Image.open(BytesIO(content)) as image:
        if image.width != size or image.height != size or getattr(image, "n_frames", 1) != 1:
            raise MediaUnavailable("Originale Panoramareferenz entspricht nicht ihrer Quellgeometrie")
        image.verify()
    progress.verify(lock=True)
    if original_panorama_record(customer_id, digest, size) is not None:
        return
    record = database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_reference_policy))
    total = database.session.scalar(
        select(func.coalesce(func.sum(func.octet_length(WebsiteImageQuality.content)), 0)).where(WebsiteImageQuality.customer_id == customer_id)
    )
    previous_size = len(record.content or b"") if record else 0
    if total - previous_size + len(content) > 50 * 1024 * 1024:
        raise MediaUnavailable("Originalreferenzen und Bildvarianten überschreiten gemeinsam die Kundengrenze")
    if record is None:
        record = WebsiteImageQuality(customer_id=customer_id, source_sha256=digest, policy=panorama_reference_policy)
        database.session.add(record)
    record.assessment, record.sha256, record.content = {"kind": "PANORAMA_ORIGINAL", "size": size}, digest, content
    database.session.commit()


def original_panorama_faces(customer_id, scene, library, maximum_size=None):
    prepared = {entry["url"]: entry for entry in library}
    result = []
    for url in scene["faces"]:
        entry = prepared.get(url)
        if not entry or entry.get("quality") != "ORIGINAL_PROJECTION":
            raise MediaUnavailable("Originale Rundgangsfläche besitzt keine gebundene vorbereitete Projektion")
        record = original_panorama_record(customer_id, entry.get("source_sha256"), scene["face_size"])
        if record is None:
            raise MediaUnavailable("Unabhängige originale Rundgangsreferenz fehlt oder wurde verändert")
        with Image.open(BytesIO(record.content)) as image:
            original = image.convert("RGB")
            if maximum_size is not None:
                original.thumbnail((maximum_size, maximum_size), Image.Resampling.LANCZOS)
            result.append(original)
    return result
