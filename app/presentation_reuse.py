from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.function_shared_requirements import page_presentation_plan, shared_page_requirements
from app.models import WebsiteImageQuality, WebsitePresentationView
from app.presentation_assessment import presentation_policy, validate_presentation_decision
from app.presentation_partitions import presentation_partition_context
from app.presentation_storage import store_presentation_image
from app.source_function_inventory import inventory_digest


def rebind_presentation_views(build, identity, views):
    for view in views:
        for target in view.get("presentation", []):
            prior = target["review"]
            saved = database.session.get(WebsiteImageQuality, (build.customer_id, prior["input_sha256"], presentation_policy))
            if saved is None or saved.sha256 != inventory_digest(saved.assessment):
                raise ValueError("Wiederverwendung benötigt den unveränderten unabhängigen Darstellungsnachweis")
            original = saved.assessment
            if not validate_presentation_decision(original["context"], original["review"]):
                raise ValueError("Fehlgeschlagene Darstellungsprüfung darf nicht wiederverwendet werden")
            page_sha, page_plan = page_presentation_plan(build.review, original["context"]["source_page"])
            context = {
                **deepcopy(original["context"]),
                "publication": identity,
                "source_sha256": inventory_digest(build.review["source"]),
                "reused_from": prior["input_sha256"],
                "rebuild_record_sha256": page_sha,
                "rebuild_plan": page_plan,
                "website_rebuild_record_sha256": inventory_digest(shared_page_requirements(build.review)),
                "website_rebuild_plan": shared_page_requirements(build.review),
            }
            assessment = {**deepcopy(original["review"]), "input_sha256": inventory_digest(context)}
            for part in assessment.get("partitions", []):
                own = presentation_partition_context(context, part["first_tile"], part["end_tile"])
                part["review"]["input_sha256"] = inventory_digest(own)
            captures = []
            for digest, tile in zip(prior["captures"], target["tiles"], strict=True):
                image = database.session.scalar(
                    select(WebsitePresentationView).where(
                        WebsitePresentationView.build_id == build.id, WebsitePresentationView.capture_sha256 == digest
                    )
                )
                if image is None or image.capture_sha256 != inventory_digest(image.proof):
                    raise ValueError("Persistenter Browserbildbeleg der Wiederverwendung fehlt")
                captures.append(store_presentation_image(build, context, tile, image.screenshot))
            value = {"context": context, "review": assessment}
            key = (build.customer_id, assessment["input_sha256"], presentation_policy)
            if database.session.get(WebsiteImageQuality, key) is None:
                database.session.add(
                    WebsiteImageQuality(
                        customer_id=build.customer_id, source_sha256=key[1], policy=key[2], assessment=value, sha256=inventory_digest(value)
                    )
                )
            target["review"] = {**assessment, "captures": captures}
    database.session.commit()
