import hashlib
from io import BytesIO

from PIL import Image

from app.agent_errors import CodexExecutionError
from app.database import database
from app.image_information_protocol import image_information_result
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_image_information import source_information_policy


def validate_text_graphic_evidence(entry, asset, customer_id, kind="TEXT_GRAPHIC"):
    try:
        digest = asset.source_sha256
        if asset.source_url != entry["url"] or asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise ValueError("Bestätigte Bildtexte gehören nicht zur tatsächlichen Originaldatei")
        if entry["sha256"] != asset.sha256:
            raise ValueError("Bestätigte Bildtexte gehören zu veränderten Bildbytes")
        record = database.session.get(WebsiteImageQuality, (customer_id, digest, source_information_policy))
        if record is None:
            raise ValueError("Unabhängiger Herkunftsnachweis der Bildtexte fehlt")
        information = image_information_result({"images": {digest: record.assessment}}, [digest])[digest]
        if information["kind"] != kind or information["uncertain"]:
            raise ValueError("Bildtexte sind nicht vollständig für eine native Textdarstellung bestätigt")
        if entry.get("source_content") is not True or entry.get("source_information") != {"source_sha256": digest, **information}:
            raise ValueError("Vorbereitete Bildtexte widersprechen ihrem unabhängigen Originalnachweis")
        with Image.open(BytesIO(asset.content)) as image:
            size = [entry["width"], entry["height"]]
            if any(type(side) is not int for side in size) or size != list(image.size):
                raise ValueError("Bestätigte Bildtexte besitzen widersprüchliche Originalmaße")
    except (CodexExecutionError, ValueError, TypeError, KeyError, OSError, AttributeError) as error:
        raise MediaUnavailable("Native Bildtexte sind nicht vollständig belegt: " + str(error)) from error
