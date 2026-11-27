from copy import deepcopy

from app.database import database
from app.models import WebsiteImageQuality
from app.rendered_media_quality import quality_passed, rendered_media_policy
from app.source_function_inventory import inventory_digest


def rebind_media_quality(build, identity, views):
    for view in views:
        for tour in view.get("panoramas", []):
            for image in tour["images"]:
                receipt = image.get("comparison", {}).get("media_quality")
                if not receipt:
                    continue
                row = database.session.get(WebsiteImageQuality, (build.customer_id, receipt["input_sha256"], rendered_media_policy))
                if row is None or row.sha256 != inventory_digest(row.assessment) or not quality_passed(row.assessment["review"]):
                    raise ValueError("Wiederverwendung benötigt den unveränderten erfolgreichen Mediennachweis")
                context = {**deepcopy(row.assessment["context"]), "publication": identity, "source_sha256": inventory_digest(build.review["source"])}
                value = {"context": context, "review": deepcopy(row.assessment["review"])}
                digest = inventory_digest(context)
                if database.session.get(WebsiteImageQuality, (build.customer_id, digest, rendered_media_policy)) is None:
                    database.session.add(
                        WebsiteImageQuality(
                            customer_id=build.customer_id,
                            source_sha256=digest,
                            policy=rendered_media_policy,
                            assessment=value,
                            sha256=inventory_digest(value),
                        )
                    )
                image["comparison"]["media_quality"] = {**receipt, "input_sha256": digest}
    database.session.commit()
