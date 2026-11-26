from collections import defaultdict
from pathlib import PurePosixPath
from urllib.parse import urldefrag, urlsplit

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.database import database
from app.models import WebsiteSourceResource
from app.rebuild_variant_sources import missing_variant_originals, unverified_variant_response
from app.resource_bitmap_frames import (
    resource_bitmap_frames,
    resource_bitmap_groups,
    resource_bitmap_kind,
    resource_bitmap_sheet,
    resource_bitmap_suffixes,
)
from app.source_function_inventory import inventory_digest


def resource_bitmap_exclusions(media):
    return {urldefrag(url)[0] for entry in media for url in [entry["url"], *entry.get("source_urls", [])]}


def resource_bitmap_urls(groups, excluded, variants=None):
    responses = {
        urldefrag(item["source"]["url"])[0]: item["source"]["response"] for group in groups if group["kind"] == "RESOURCE" for item in group["items"]
    }
    variants = variants or {}
    result = {
        urldefrag(item["source"]["url"])[0]
        for group in groups
        if group["kind"] == "MEDIA"
        for item in group["items"]
        if PurePosixPath(urlsplit(item["source"]["url"]).path).suffix.lower() in resource_bitmap_suffixes
    } - excluded
    return result | {
        url
        for group in groups
        if group["kind"] == "MEDIA"
        for item in group["items"]
        if (url := urldefrag(item["source"]["url"])[0]) in variants and unverified_variant_response(responses.get(url), variants[url])
    }


def resource_bitmap_rows(build_id, source_sha256, urls):
    rows = database.session.scalars(
        select(WebsiteSourceResource)
        .where(
            WebsiteSourceResource.build_id == build_id,
            WebsiteSourceResource.source_sha256 == source_sha256,
            WebsiteSourceResource.url.in_(urls),
        )
        .options(defer(WebsiteSourceResource.content))
    ).all()
    result = defaultdict(list)
    for row in rows:
        result[urldefrag(row.url)[0]].append(row)
    return result


def resource_bitmap_views(rows, groups, excluded, page_index, cache, variants=None):
    responses = {
        urldefrag(item["source"]["url"])[0]: item["source"]["response"] for group in groups if group["kind"] == "RESOURCE" for item in group["items"]
    }
    frames, variant_frames = [], []
    for url in sorted(resource_bitmap_urls(groups, excluded, variants)):
        response = responses.get(url)
        if not response:
            raise ValueError("Originalressourcen-Bild besitzt keinen vollständigen eigenen Antwortbeleg")
        if response.get("status") == "UNAVAILABLE":
            continue
        if response.get("status") != "CAPTURED":
            raise ValueError("Originalressourcen-Bild besitzt einen unbekannten Sicherungszustand")
        matches = [row for row in rows[url] if row.sha256 == response["sha256"] and row.final_url == response["final_url"]]
        if len(matches) != 1:
            raise ValueError("Originalressourcen-Bild fehlt in seinem eigenen gesicherten Quellbestand")
        row = matches[0]
        identity = {"url": row.url, "final_url": row.final_url, "sha256": row.sha256}
        if row.resource_key != inventory_digest(identity):
            raise ValueError("Originalressourcen-Bild besitzt eine widersprüchliche Herkunftskennung")
        if row.size != response["bytes"] or row.content_type != response["content_type"]:
            raise ValueError("Originalressourcen-Bild widerspricht seinem eigenen vollständigen Herkunftsnachweis")
        if row.resource_key not in cache:
            identity = {
                "resource_key": row.resource_key,
                "url": row.url,
                "final_url": row.final_url,
                "content_type": row.content_type,
                "resource_sha256": row.sha256,
                "resource_bytes": row.size,
            }
            cache[row.resource_key] = resource_bitmap_frames(row.content, identity)
        selected = variant_frames if variants and unverified_variant_response(response, variants.get(url)) else frames
        selected.extend(cache[row.resource_key])
    result = []
    for group in [*resource_bitmap_groups(frames), *resource_bitmap_groups(variant_frames)]:
        key = ("sheet", inventory_digest([entry[0] for entry in group]))
        if key not in cache:
            cache[key] = resource_bitmap_sheet(group, page_index)
        entry, content = cache[key]
        bindings = {
            member["url"]: {key: variants[member["url"]][key] for key in ("path", "sha256")}
            for member in entry["members"]
            if variants and unverified_variant_response(responses[member["url"]], variants.get(member["url"]))
        }
        result.append(({**entry, "page_index": page_index, **({"compare_prepared_variants": bindings} if bindings else {})}, content))
    return result


def original_resource_visual_metadata(build_id, review, catalogue, media):
    pages = defaultdict(lambda: defaultdict(list))
    for item in catalogue["items"]:
        if item["kind"] not in {"MEDIA", "RESOURCE"}:
            continue
        for page_index in {origin["page"] for origin in item["origins"] if type(origin["page"]) is int}:
            pages[page_index][item["kind"]].append(item)
    excluded = resource_bitmap_exclusions(media)
    variants = missing_variant_originals(media)
    groups = [{"kind": kind, "items": items} for kinds in pages.values() for kind, items in kinds.items()]
    rows = resource_bitmap_rows(build_id, inventory_digest(review["source"]), resource_bitmap_urls(groups, excluded, variants))
    result, cache = [], {}
    for page_index, kinds in sorted(pages.items()):
        groups = [{"kind": kind, "items": items} for kind, items in kinds.items()]
        result.extend(entry for entry, _ in resource_bitmap_views(rows, groups, excluded, page_index, cache, variants))
    return result


def original_resource_visual_inputs(build_id, context):
    entries = context.get("prepared_visual_evidence", [])
    if any(not isinstance(entry, dict) for entry in entries):
        raise ValueError("Vorbereitete Nachbau-Bildreferenz benötigt ihre vollständige Herkunft")
    expected = [entry for entry in entries if entry.get("kind") == resource_bitmap_kind]
    if "groups" not in context:
        if expected:
            raise ValueError("Originalressourcen-Übersicht benötigt ihre vollständigen eigenen Originalpositionen")
        return []
    groups = context["groups"]
    materials = context.get("prepared_materials", {})
    media = [*materials.get("media", []), *materials.get("original_image_references", [])]
    excluded = resource_bitmap_exclusions(media)
    variants = missing_variant_originals(media) if any("compare_prepared_variants" in entry for entry in expected) else {}
    rows = resource_bitmap_rows(build_id, context["source_sha256"], resource_bitmap_urls(groups, excluded, variants))
    actual = resource_bitmap_views(rows, groups, excluded, context["page_index"], {}, variants)
    if [entry for entry, _ in actual] != expected:
        raise ValueError("Originalressourcen-Übersicht enthält fehlende, fremde oder veränderte eigene Bildzustände")
    return [content for _, content in actual]
