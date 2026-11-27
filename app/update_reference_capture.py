import secrets
from datetime import UTC, datetime, timedelta

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.models import Customer, WebsiteBuild
from app.panorama_snapshot import read_browser_snapshot_content
from app.presentation_storage import store_presentation_image
from app.preview_address import preview_url
from app.preview_health_access import health_authorization
from app.source_function_cleanup import remove_function_request
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import read_function_receipt
from app.source_interaction_program import interaction_program_sha256
from app.update_interaction_capture import receive_update_interactions, update_interaction_resume
from app.update_rendered_baseline import rendered_update_document
from app.website_publication import published_website


def capture_update_references(progress, repository, tree, references, missing):
    publication = published_website(repository.slug)
    if not publication or publication.get("source_tree") != tree:
        raise ValueError("Ausgangsansichten benötigen die unveränderte veröffentlichte Update-Ausgangsversion")
    requests, responses = browser_directories()
    current = progress.state.get("update_reference_capture")
    if current:
        response = responses / (current["id"] + ".json")
        if response.exists():
            try:
                proof = read_function_receipt(response)
                expected = {key: current[key] for key in ("id", "path", "source_tree")}
                if any(proof.get(key) != value for key, value in expected.items()) or proof.get("status") != "PASSED":
                    progress.save("UPDATE_REFERENCE_FAILED", update_reference_capture=None)
                    remove_function_request(requests, current["id"])
                    raise ValueError("Automatische Update-Ausgangsaufnahme ist fehlgeschlagen: " + str(proof.get("error"))[:400])
                if {view["width"] for view in proof["views"]} != {1440, 390} or len(proof["views"]) != 2:
                    raise ValueError("Update-Ausgangsaufnahme benötigt Desktop und Mobil")
                if published_website(repository.slug) != current["publication"]:
                    raise ValueError("Website-Veröffentlichung wurde während der Ausgangsaufnahme verändert")
                checked_at = datetime.fromisoformat(proof["checked_at"])
                if checked_at.tzinfo is None or checked_at > datetime.now(UTC) + timedelta(seconds=1):
                    raise ValueError("Update-Ausgangsaufnahme besitzt keine gültige tatsächliche Aufnahmezeit")
                if not receive_update_interactions(progress, current, proof["views"]):
                    progress.save("UPDATE_INTERACTIONS", update_reference_capture=None)
                    remove_function_request(requests, current["id"])
                    raise JobDeferred("UPDATE_INTERACTIONS_PENDING", 1)
                original = dict(progress.state.get("update_source", {}))
                rendered = dict(original.get("rendered_documents", {}))
                own = dict(rendered.get(current["path"], {}))
                for view in proof["views"]:
                    own[str(view["width"])] = rendered_update_document(view["html"], preview_url(repository.slug), current["path"])
                    content = read_browser_snapshot_content(current, view["width"], view["image"], checked_at, maximum_height=24000)
                    context = {
                        "source_sha256": inventory_digest(progress.state["source"]),
                        "publication": current["publication"],
                        "source_page": list(progress.state.get("update_source", progress.state["source"])["documents"]).index(current["path"]),
                        "width": view["width"],
                        "target": {"path": current["path"]},
                    }
                    build = database.session.get(WebsiteBuild, progress.build_id)
                    digest = store_presentation_image(build, context, {"top": 0, "image": view["image"]}, content)
                    references[str(view["width"]) + ":" + current["path"]] = {
                        "build_id": progress.build_id,
                        "capture_sha256": digest,
                        "screenshot_sha256": view["image"]["sha256"],
                        "source_tree": tree,
                        "height": view["height"],
                        "full_page": True,
                    }
                rendered[current["path"]] = own
                original["rendered_documents"] = rendered
                progress.save("UPDATE_REFERENCE_CAPTURED", update_reference_capture=None, update_reference_views=references, update_source=original)
                remove_function_request(requests, current["id"])
                return references
            except (ValueError, KeyError, TypeError, OSError):
                progress.save("UPDATE_REFERENCE_FAILED", update_reference_capture=None)
                remove_function_request(requests, current["id"])
                raise

        if datetime.fromisoformat(current["expires_at"]) > datetime.now(UTC):
            raise JobDeferred("UPDATE_REFERENCE_CAPTURE_PENDING", 3)
        remove_function_request(requests, current["id"])
        progress.save("UPDATE_REFERENCE_FAILED", update_reference_capture=None)
        raise ValueError("Update-Ausgangsaufnahme hat ihr Zeitlimit überschritten")
    path = missing[0].split(":", 1)[1]
    build = database.session.get(WebsiteBuild, progress.build_id)
    customer = database.session.get(Customer, build.customer_id)
    current = {
        "id": secrets.token_hex(16),
        "path": path,
        "source_tree": tree,
        "program_sha256": interaction_program_sha256(),
        "publication": publication,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=85)).isoformat(),
    }
    task = {
        "kind": "update-reference",
        "build_id": progress.build_id,
        "slug": repository.slug,
        "origin": preview_url(repository.slug),
        "authorization": health_authorization(customer, publication),
        "interaction_resume": update_interaction_resume(progress.state, path, tree),
        **{key: current[key] for key in ("id", "path", "source_tree", "expires_at")},
    }
    publish_browser_request(requests, current["id"], task)
    progress.save("UPDATE_REFERENCE_CAPTURE", update_reference_capture=current, update_reference_views=references)
    raise JobDeferred("UPDATE_REFERENCE_CAPTURE_PENDING", 3)
