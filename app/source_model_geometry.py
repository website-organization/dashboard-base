import hashlib
import json
import struct
from io import BytesIO
from urllib.parse import urljoin, urlsplit

from PIL import Image

from app.source_function_inventory import inventory_digest


def model_asset_addresses(document):
    address = document.get("final_url", "")
    if document["status"] == "MODEL_VIEWER_ELEMENT":
        candidates = [entry["src"] for entry in document["models"]]
    elif document["status"] == "ACTIVE_MODEL_DECLARED":
        version = document.get("version")
        filename, directory = document["model_filename"], document["model_directory"]
        if type(version) is not int or "/" in filename or "\\" in filename:
            return []
        candidates = [urljoin(address, "/" + directory.strip("/") + "/" + filename) + "?ncache=" + str(version)]
    else:
        return []
    result = []
    for candidate in candidates:
        parsed = urlsplit(candidate)
        own_http = parsed.scheme in {"http", "https"} and parsed.netloc == urlsplit(address).netloc
        if own_http and parsed.path.lower().endswith(".glb") and candidate not in result:
            result.append(candidate)
    return result


def model_viewer_binding(document, models):
    return inventory_digest({"policy": 1, "document": document["document_sha256"], "url": document["final_url"], "models": models})


def glb_geometry(content, *, texture_images=None):
    if len(content) < 28 or struct.unpack_from("<4sII", content) != (b"glTF", 2, len(content)):
        raise ValueError("3D-Datei besitzt keinen vollständigen glTF-2.0-Container")
    length, kind = struct.unpack_from("<I4s", content, 12)
    offset = 20 + length
    if kind != b"JSON" or length % 4 or offset + 8 > len(content):
        raise ValueError("3D-Datei besitzt keinen gültigen JSON-Abschnitt")
    source = json.loads(content[20:offset])
    length, kind = struct.unpack_from("<I4s", content, offset)
    if kind != b"BIN\x00" or offset + 8 + length != len(content) or length % 4:
        raise ValueError("3D-Datei besitzt keinen vollständigen eingebetteten Binärabschnitt")
    if not isinstance(source, dict) or not all(isinstance(source.get(k), list) and source[k] for k in ("meshes", "scenes", "nodes", "buffers")):
        raise ValueError("3D-Datei benötigt benutzbare Szenen, Geometrie und Puffer")
    buffers = source["buffers"]
    if len(buffers) != 1 or "uri" in buffers[0] or type(buffers[0].get("byteLength")) is not int or not 0 <= length - buffers[0]["byteLength"] <= 3:
        raise ValueError("3D-Datei benötigt einen vollständig gebundenen internen Geometriepuffer")
    binary = memoryview(content)[offset + 8 :]
    textures = []
    for image in source.get("images", []):
        index = image.get("bufferView")
        if type(index) is not int or not 0 <= index < len(source.get("bufferViews", [])) or "uri" in image:
            raise ValueError("3D-Textur benötigt eine eigene vollständig erfasste Bildquelle")
        view = source["bufferViews"][index]
        start, size = view.get("byteOffset", 0), view["byteLength"]
        if view.get("buffer") != 0 or type(start) is not int or type(size) is not int:
            raise ValueError("3D-Textur besitzt keinen gültigen Ausschnitt im Modellpuffer")
        if start < 0 or size < 1 or start + size > buffers[0]["byteLength"]:
            raise ValueError("3D-Textur liegt außerhalb des gesicherten Modellpuffers")
        data = binary[start : start + size]
        with Image.open(BytesIO(data)) as picture:
            width, height = picture.size
            picture.verify()
        digest = hashlib.sha256(data).hexdigest()
        textures.append({"sha256": digest, "width": width, "height": height})
        if texture_images is not None and digest not in texture_images:
            texture_images[digest] = bytes(data)
    return {"meshes": len(source["meshes"]), "scenes": len(source["scenes"]), "nodes": len(source["nodes"]), "textures": textures}
