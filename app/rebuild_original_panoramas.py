import hashlib
from io import BytesIO

from PIL import Image, ImageDraw
from sqlalchemy import select

from app.database import database
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest

original_panorama_overview = "ORIGINAL_PANORAMA_TEXTURES"


def original_panorama_urls(source):
    result = {}
    for index, page in enumerate(source["pages"]):
        scenes = [scene for tour in page.get("panoramas", []) for scene in tour["scenes"]]
        if scenes:
            urls = {url for scene in scenes for url in scene["faces"]}
            urls.update(url for scene in scenes for variant in scene.get("inputs", []) for url in variant["faces"])
            result[index] = sorted(urls)
    return result


def panorama_original_sheets(build_id, source_sha256, page_index, urls):
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == build_id,
            WebsiteSourceResource.source_sha256 == source_sha256,
            WebsiteSourceResource.url.in_(urls),
        )
    )
    originals = {}
    for row in rows:
        if row.url in originals and originals[row.url].sha256 != row.sha256:
            raise ValueError("Original-Panoramafläche besitzt widersprüchliche gesicherte Antworten")
        originals[row.url] = row
    if set(originals) != set(urls):
        raise ValueError("Original-Panoramafläche fehlt im gesicherten Archiv")
    results = []
    for start in range(0, len(urls), 80):
        current = urls[start : start + 80]
        sheet = Image.new("RGB", (1280, ((len(current) + 7) // 8) * 188), "#d8dee9")
        drawing = ImageDraw.Draw(sheet)
        members = []
        for index, url in enumerate(current):
            row = originals[url]
            if hashlib.sha256(row.content).hexdigest() != row.sha256 or len(row.content) != row.size:
                raise ValueError("Gesicherte Original-Panoramafläche wurde verändert")
            with Image.open(BytesIO(row.content)) as opened:
                image = opened.convert("RGB")
                size = image.size
            image.thumbnail((160, 160), Image.Resampling.LANCZOS)
            left, top = index % 8 * 160, index // 8 * 188
            sheet.paste(image, (left, top + 28))
            drawing.text((left, top), str(start + index + 1), fill="black")
            members.append({"url": url, "sha256": row.sha256, "bytes": row.size, "width": size[0], "height": size[1]})
        content = BytesIO()
        sheet.save(content, format="PNG")
        blob = content.getvalue()
        results.append(
            (
                {
                    "kind": original_panorama_overview,
                    "page_index": page_index,
                    "members": members,
                    "bytes": len(blob),
                    "width": sheet.width,
                    "height": sheet.height,
                    "sha256": hashlib.sha256(blob).hexdigest(),
                },
                blob,
            )
        )
    return results


def original_panorama_materials(build_id, source):
    grouped = original_panorama_urls(source)
    entries = [{"url": url} for urls in grouped.values() for url in urls]
    evidence = [entry for index, urls in grouped.items() for entry, _ in panorama_original_sheets(build_id, inventory_digest(source), index, urls)]
    return entries, evidence


def original_panorama_inputs(build_id, context):
    expected = [entry for entry in context["prepared_visual_evidence"] if entry.get("kind") == original_panorama_overview]
    if not expected:
        return []
    urls = [member["url"] for entry in expected for member in entry["members"]]
    actual = panorama_original_sheets(build_id, context["source_sha256"], context["page_index"], urls)
    if [entry for entry, _ in actual] != expected:
        raise ValueError("Original-Panoramaübersicht widerspricht ihren unveränderten Archivantworten")
    return [content for _, content in actual]
