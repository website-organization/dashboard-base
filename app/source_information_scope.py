import re
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.rebuild_source_projection import planned_original_source
from app.rebuild_static_aliases import planned_alias_entries
from app.source_document import SourceDocument
from app.source_media_scope import source_media_scope, visible_source_media
from app.source_navigation_title import navigation_mounts, navigation_title_binding
from app.source_page_scope import source_page_documents
from app.source_runtime_texts import source_runtime_texts
from app.source_text_constants import rendered_source_files
from app.source_text_normalization import normalized_text


def source_information_scope(review, page):
    path = page["path"]
    original = planned_original_source(review)["pages"][page["source_page"]]
    section = re.compile(re.escape(str(PurePosixPath(path).with_suffix(""))) + r"-(?:part|abschnitt)-[1-9][0-9]*\.html")
    documents = {}
    files = {entry["path"]: entry["content"].encode() for entry in review["response"]["files"]}
    for name, content in rendered_source_files(files).items():
        entry = {"path": name, "content": content.decode()}
        name = entry["path"]
        if name != path and name not in page.get("additional_paths", []) and not section.fullmatch(name):
            continue
        if name in documents:
            raise ValueError("Informationsprüfung enthält eine doppelte Website-Seite")
        parser = SourceDocument("https://website.invalid/" + name, include_hidden=False)
        parser.feed(entry["content"])
        parser.close()
        documents[name] = parser.document()
    own = source_page_documents(path, documents)
    own.update({name: documents[name] for name in page.get("additional_paths", []) if name in documents})
    if path not in own:
        raise ValueError("Veröffentlichte Pflichtseite fehlt vor der sichtbaren Informationsprüfung")
    visible = visible_source_media(original)
    runtime = {normalized_text(text) for text in source_runtime_texts(original)}
    texts = [text for text in original["text"] if normalized_text(text) not in runtime]
    for entry in review.get("media_library", []):
        facts = entry.get("source_information")
        if facts and facts["kind"] == "TEXT_GRAPHIC" and visible & {entry["url"], *entry.get("source_urls", [])}:
            if facts["uncertain"]:
                raise ValueError("Original-Bildinformation ist noch ungeklärt")
            texts.extend(facts["texts"])
    result = {"paths": list(own), "texts": texts, "media": source_media_scope(review, original)}
    if mounts := navigation_mounts(review.get("interaction_bindings", []), page["source_page"]):
        result["navigation_mounts"] = mounts
    if title := navigation_title_binding(review.get("interaction_bindings", []), page["source_page"]):
        result["navigation_title"] = {"text": title["text"], "path": path, "mount": title["mount"]}
    aliases = planned_alias_entries(review, review["source"]).get(page["source_page"])
    if aliases:
        result["aliases"] = sorted({urlsplit(entry["original"]).path for entry in aliases["entries"]})
    return result
