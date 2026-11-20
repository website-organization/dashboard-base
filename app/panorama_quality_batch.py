from app.database import database
from app.image_quality_cli import image_quality_call
from app.image_quality_prompt import original_image_quality_prompt
from app.image_quality_protocol import quality_result, quality_schema
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.panorama_quality_output import panorama_output_policy
from app.source_function_inventory import inventory_digest


def audit_panorama_outputs(progress, customer_id, outputs):
    identities = {inventory_digest(entry["identity"]): entry for entry in outputs.values()}
    pending = [
        (digest, entry)
        for digest, entry in identities.items()
        if database.session.get(WebsiteImageQuality, (customer_id, digest, panorama_output_policy)) is None
    ]
    while pending:
        batch, size = {}, 0
        while pending:
            digest, entry = pending[0]
            image_digest = entry["identity"]["output_sha256"]
            additional = 0 if image_digest in batch else len(entry["content"])
            if len(batch) >= 8 or size + additional > 40 * 1024 * 1024:
                break
            pending.pop(0)
            batch.setdefault(image_digest, {"entry": entry, "identities": []})["identities"].append(digest)
            size += additional
        if not batch:
            raise MediaUnavailable("Panorama-Ausgabeprüfung überschreitet die begrenzte Referenzgröße")
        digests = list(batch)
        metadata = [
            {"source_sha256": digest, "width": item["entry"]["identity"]["size"][0], "height": item["entry"]["identity"]["size"][1]}
            for digest, item in batch.items()
        ]
        progress.verify()
        values = quality_result(
            image_quality_call(
                [item["entry"]["content"] for item in batch.values()], original_image_quality_prompt(metadata, True), quality_schema(digests)
            ),
            digests,
        )
        for item, quality in zip(batch.values(), values, strict=True):
            for digest in item["identities"]:
                progress.verify(lock=True)
                value = {"identity": identities[digest]["identity"], "quality": quality}
                database.session.add(
                    WebsiteImageQuality(
                        customer_id=customer_id, source_sha256=digest, policy=panorama_output_policy, assessment=value, sha256=inventory_digest(value)
                    )
                )
                database.session.commit()
