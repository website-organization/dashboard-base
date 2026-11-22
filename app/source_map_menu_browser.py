import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from sqlalchemy import and_, or_, select

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.models import WebsiteSourceResource
from app.source_audit_archive import publish_audit_rows, release_original_archive
from app.source_audit_execution import original_archive_available
from app.source_audit_receipt import original_audit_receipt
from app.source_audit_storage import store_original_audit, stored_original_audit
from app.source_function_execution import remove_function_request
from app.source_function_files import publish_function_payload
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import read_function_receipt
from app.source_map_menu_evidence import confirmed_map_menus, map_menu_binding
from app.source_model_replay import collect_viewer_dependencies


def map_menu_archive(progress, requests, identifier, binding, runtime, original):
    url = urlsplit(original["url"])
    origin = url.scheme + "://" + url.netloc + "/"
    resource = WebsiteSourceResource
    source = progress.state["original_audit"]["source_sha256"]
    rows = database.session.scalars(
        select(resource)
        .where(
            resource.build_id == progress.build_id,
            or_(and_(resource.source_sha256 == source, resource.url.startswith(origin, autoescape=True)), resource.source_sha256 == runtime),
        )
        .order_by(resource.url)
        .execution_options(yield_per=8)
    )
    return publish_audit_rows(requests, identifier, binding, rows)


def prepare_map_menu_browser(progress, workspace):
    maps = {map_menu_binding(value): value for page in progress.state["source"]["pages"] for value in page.get("embedded_maps", [])}
    state = dict(progress.state.get("map_menu_browser", {}))
    if not maps and not state:
        return
    requests, responses = browser_directories()
    current = state.get("current")
    if current and state.get("binding") not in maps:
        remove_function_request(requests, current["id"])
        release_original_archive(requests, current["id"])
        state = {"pages": state.get("pages", {}), "current": None}
        progress.save(progress.state["stage"], map_menu_browser=state)
    pages = {key: value for key, value in state.get("pages", {}).items() if key in maps}
    stage = progress.state["stage"]
    if set(pages) != set(state.get("pages", {})) or maps and state.get("total") != len(maps):
        state.update(pages=pages, total=len(maps))
        progress.save(stage, map_menu_browser=state)
    for binding, original in maps.items():
        if binding in pages:
            stored_original_audit(progress.build_id, binding, 0, pages[binding])
            continue
        runtime = inventory_digest({"map_browser_runtime": binding})
        current = state.get("current")
        if not current:
            current = {"id": secrets.token_hex(16), "page_index": 0, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
            state.update(binding=binding, address=original["frame_url"], total=len(maps), current=current, pages=pages, archive=None)
            progress.save(stage, map_menu_browser=state)
        if state["binding"] != binding:
            raise ValueError("Offener Originalbrowser-Auftrag gehört zu einer anderen Karte")
        identifier = current["id"]
        try:
            if not state.get("archive") or not original_archive_available(requests, identifier, state["archive"]):
                state["archive"] = map_menu_archive(progress, requests, identifier, binding, runtime, original)
                progress.save(stage, map_menu_browser=state)
            manifest = state["archive"]
            response = responses / (identifier + ".json")
            if not response.exists() and not response.is_symlink():
                if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
                    raise ValueError("Originalbrowser-Auftrag für die Kartenmenüs ist abgelaufen")
                payload = {
                    "source_sha256": binding,
                    "archive_id": identifier,
                    "manifest_sha256": manifest["sha256"],
                    "url": original["url"],
                    "document_sha256": original["response_sha256"],
                    "aliases": [],
                    "map_frame_url": original["frame_url"],
                }
                digest = publish_function_payload(requests, identifier, payload)
                if current.get("payload_sha256", digest) != digest:
                    raise ValueError("Kartenmenü-Auftrag wurde nach seiner Beauftragung verändert")
                if "payload_sha256" not in current:
                    current["payload_sha256"] = digest
                    progress.save(stage, map_menu_browser=state)
                publish_browser_request(requests, identifier, {"kind": "original-audit", "build_id": progress.build_id, **current})
                raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
            page = {"url": original["url"], "document_sha256": original["response_sha256"], "text": [], "links": [], "media": [], "map_viewer": True}
            views = original_audit_receipt(read_function_receipt(response), current, progress.build_id, binding, manifest, page, responses)
            missing = state.setdefault("unavailable", {})
            if collect_viewer_dependencies(progress, original["url"], views, workspace, missing, runtime_identity=runtime):
                state["round"] = state.get("round", 0) + 1
                if state["round"] > 16:
                    raise ValueError("Die Kartenmenüs fordern fortlaufend weitere Originalmodule an")
            else:
                observations = confirmed_map_menus(original, views)
                progress.verify(lock=True)
                record = store_original_audit(progress.build_id, binding, 0, current, page, views)
                record.pop("findings")
                pages[binding] = {**record, "observations": observations, "observations_sha256": inventory_digest(observations)}
                state.update(pages=pages, round=0, unavailable={})
        except (OSError, ValueError, TypeError, KeyError):
            database.session.rollback()
            state.update(current=None, archive=None)
            progress.save(stage, map_menu_browser=state)
            remove_function_request(requests, identifier)
            release_original_archive(requests, identifier)
            raise
        state.update(current=None, archive=None)
        progress.save(stage, map_menu_browser=state)
        remove_function_request(requests, identifier)
        release_original_archive(requests, identifier)
        raise JobDeferred("SOURCE_AUDIT_DEPENDENCIES", 1)
