from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit
import hashlib

from app.source_document import SourceDocument


def update_information_scope(review, page):
    files = {entry["path"]: entry["content"] for entry in review.get("response", {}).get("files", [])}
    content = files.get(page["path"])
    if content is None:
        raise ValueError("Gesicherter Updatekandidat enthält die zu prüfende Seite nicht")
    parser = SourceDocument("https://website.invalid/" + page["path"], include_hidden=False)
    parser.feed(content)
    parser.close()
    document = parser.document()
    artifact = review.get("validated_artifact", {}).get("files", {})
    media = {}
    for entry in document.get("media", []):
        if entry.get("initially_hidden") or entry.get("kind") not in {"img", "image", "source", "poster", "background"}:
            continue
        address = urlsplit(entry["url"])
        if address.hostname != "website.invalid":
            continue
        path = unquote(address.path.lstrip("/"))
        if ".." in PurePosixPath(path).parts:
            raise ValueError("Updatebild verweist außerhalb der eigenen Website")
        digest = review.get("candidate_files", {}).get(path) or artifact.get(path)
        if not digest and path in files:
            digest = hashlib.sha256(files[path].encode()).hexdigest()
        if not digest:
            raise ValueError("Sichtbares Updatebild fehlt im geprüften Artefakt: " + path)
        media[digest] = {"sha256": digest, "native_width": None, "native_height": None}
    return {"paths": [page["path"]], "texts": document.get("text", []), "media": list(media.values())}
