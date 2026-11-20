import hashlib
import math
from io import BytesIO

from PIL import Image

from app.media_process import MediaUnavailable

panorama_projection_policy = 2


def panorama_original_faces(source):
    result = {}
    for page in source["pages"]:
        for tour in page.get("panoramas", []):
            for scene in tour["scenes"]:
                if scene.get("unsupported_nodes"):
                    raise MediaUnavailable("Original-Panorama enthält noch nicht vollständig übernommene Funktionen")
                geometry = {"scale": scene["tile_scale"], "size": scene["face_size"]}
                for url in scene["faces"]:
                    if url in result and result[url] != geometry:
                        raise MediaUnavailable("Original-Panoramabild besitzt widersprüchliche Projektionsvorgaben")
                    result[url] = geometry
    return result


def project_original_face(metadata, content, geometry):
    scale, size = geometry["scale"], geometry["size"]
    if type(scale) not in {int, float} or not math.isfinite(scale) or not 1 <= scale <= 2:
        raise MediaUnavailable("Original-Panorama besitzt keine vollständig abgedeckte Würfelprojektion")
    with Image.open(BytesIO(content)) as image:
        if image.width != image.height or image.width != size or getattr(image, "n_frames", 1) != 1:
            raise MediaUnavailable("Original-Panoramabild entspricht nicht seinen deklarierten quadratischen Flächen")
        if scale == 1:
            return metadata, content
        extent = image.width / scale
        if extent < 64:
            raise MediaUnavailable("Original-Panoramaprojektion enthält zu wenige echte Bildpunkte")
        offset = (image.width - extent) / 2
        mode = "RGBA" if "A" in image.getbands() else "RGB"
        corrected = image.convert(mode).resize(
            (round(extent), round(extent)), Image.Resampling.LANCZOS, box=(offset, offset, offset + extent, offset + extent)
        )
        output = BytesIO()
        corrected.save(output, format="WEBP", lossless=True, method=0, exact=True)
    content = output.getvalue()
    if not 0 < len(content) <= 20 * 1024 * 1024:
        raise MediaUnavailable("Geometrisch übernommene Panoramafläche überschreitet die Dateigrenze")
    return {**metadata, "extension": ".webp", "content_type": "image/webp", "sha256": hashlib.sha256(content).hexdigest()}, content
