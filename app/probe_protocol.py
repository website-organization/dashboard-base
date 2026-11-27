import re

from app.site_health_result import inspection_result
from app.source_catalog_contract import catalog_states_valid
from app.source_limits import maximum_source_pages, maximum_source_requests
from app.source_umap_contract import umap_records_valid


def source_result(value):
    if not isinstance(value, dict) or not {"source_url", "pages"} <= set(value) <= {
        "source_url",
        "pages",
        "unavailable_pages",
        "capture_pending",
        "capture_findings",
    }:
        return False
    pending = value.get("capture_pending", [])
    if not isinstance(pending, list) or len(pending) > maximum_source_requests:
        return False
    if any(not isinstance(url, str) or not 0 < len(url) <= 4096 for url in pending):
        return False
    findings = value.get("capture_findings", [])
    if not isinstance(findings, list) or any(not isinstance(entry, str) or len(entry) > 4000 for entry in findings):
        return False
    unavailable = value.get("unavailable_pages", [])
    if not isinstance(unavailable, list) or len(unavailable) > maximum_source_requests:
        return False
    for entry in unavailable:
        if not isinstance(entry, dict) or set(entry) != {"url", "status"}:
            return False
        if not isinstance(entry["url"], str) or not 0 < len(entry["url"]) <= 4096:
            return False
        if type(entry["status"]) is not int or entry["status"] not in {404, 410}:
            return False
    if not isinstance(value["source_url"], str) or not 0 < len(value["source_url"]) <= 4096:
        return False
    pages = value["pages"]
    if not isinstance(pages, list) or not 0 < len(pages) <= maximum_source_pages:
        return False
    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("title"), str) or type(page.get("viewport")) is not bool:
            return False
        if not catalog_states_valid(page) or not umap_records_valid(page):
            return False
        language = page.get("language")
        if "behavior_version" in page and (type(page["behavior_version"]) is not int or page["behavior_version"] != 3):
            return False
        if "language" in page and (
            not isinstance(language, str) or len(language) > 64 or not re.fullmatch(r"(?:[A-Za-z]{2,8}|[ix])(?:-[A-Za-z0-9]{1,8})*", language)
        ):
            return False
        if not isinstance(page.get("url"), str) or not 0 < len(page["url"]) <= 4096:
            return False
        if "content_state" in page and (not isinstance(page["content_state"], str) or page["content_state"] not in {"NAVIGATION_ONLY", "SPARSE"}):
            return False
        digest = page.get("document_sha256")
        if "document_sha256" in page and (not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            return False
        for field in ["links", "media", "forms", "interactive_elements", "scripts"]:
            if not isinstance(page.get(field), list) or any(not isinstance(entry, dict) for entry in page[field]):
                return False
        for field in ["text", "anchors", "aliases"]:
            if not isinstance(page.get(field), list) or any(not isinstance(entry, str) for entry in page[field]):
                return False
        if not page["text"] and not panorama_page_result(page):
            return False
    return pages[0]["url"] == value["source_url"]


def panorama_page_result(page):
    tours = page.get("panoramas")
    if not isinstance(tours, list) or not 1 <= len(tours) <= 4:
        return False
    for tour in tours:
        if not isinstance(tour, dict) or not isinstance(tour.get("initial"), str) or not isinstance(tour.get("scenes"), list):
            return False
        scenes = tour["scenes"]
        if not 1 <= len(scenes) <= 64 or tour["initial"] not in [scene.get("url") for scene in scenes if isinstance(scene, dict)]:
            return False
        for scene in scenes:
            if not isinstance(scene, dict) or not isinstance(scene.get("url"), str) or not isinstance(scene.get("faces"), list):
                return False
            if not isinstance(scene.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", scene["sha256"]):
                return False
            if len(scene["faces"]) != 6 or any(not isinstance(url, str) or not url.startswith(("https://", "http://")) for url in scene["faces"]):
                return False
    return True


def health_response(value):
    required = {"status", "html", "location"}
    if not isinstance(value, dict) or not required <= set(value) <= required | {"release", "content_sha256"}:
        return False
    if value["status"] is not None and (type(value["status"]) is not int or not 100 <= value["status"] <= 599):
        return False
    if type(value["html"]) is not bool or not isinstance(value["location"], str) or len(value["location"]) > 4096:
        return False
    if "release" in value and (not isinstance(value["release"], str) or len(value["release"]) > 4096):
        return False
    digest = value.get("content_sha256")
    return digest is None or isinstance(digest, str) and bool(re.fullmatch(r"[0-9a-f]{64}", digest))


def health_result(value, url, authorization, anonymous_status):
    if not isinstance(value, dict) or set(value) != {"status", "failures", "responses"}:
        return False
    if not isinstance(value["status"], str) or value["status"] not in {"PASSED", "FAILED"}:
        return False
    if not isinstance(value["failures"], list) or any(not isinstance(entry, str) for entry in value["failures"]):
        return False
    responses = value["responses"]
    if not isinstance(responses, dict) or set(responses) != {"http", "https_anonymous", "https"}:
        return False
    if not all(health_response(response) for response in responses.values()):
        return False
    if authorization is None and responses["https"] != responses["https_anonymous"]:
        return False
    return value == inspection_result(responses, url, authorization, anonymous_status)
