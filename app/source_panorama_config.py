import hashlib
import math

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from app.source_http import SourceUnavailable
from app.source_panorama_references import panorama_address, panorama_config_address


def panorama_number(value, minimum, maximum):
    try:
        number = float(value)
        if math.isfinite(number) and minimum <= number <= maximum:
            return number
    except (TypeError, ValueError, OverflowError):
        pass
    raise SourceUnavailable("Panorama-Konfiguration enthält einen ungültigen geometrischen Wert")


def panorama_configuration(url, content):
    if not 0 < len(content) <= 131072:
        raise SourceUnavailable("Panorama-Konfiguration überschreitet die Dateigrenze")
    try:
        root = ElementTree.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except (ElementTree.ParseError, DefusedXmlException):
        raise SourceUnavailable("Panorama-Konfiguration enthält kein sicheres vollständiges XML") from None
    if root.tag != "panorama" or len(list(root.iter())) > 512:
        raise SourceUnavailable("Original-Panoramaformat ist nicht vollständig lesbar")
    inputs = []
    for element in root:
        if element.tag not in {"input", "altinput"}:
            continue
        size = panorama_number(element.get("tilesize"), 1, 16384)
        scale = panorama_number(element.get("tilescale", "1"), 0.5, 2)
        faces = [panorama_address(url, element.get(f"tile{index}url")) for index in range(6)]
        inputs.append({"size": size, "scale": scale, "faces": faces, "attributes": dict(element.attrib)})
    if not inputs:
        raise SourceUnavailable("Panorama besitzt keine vollständigen ursprünglichen Würfelflächen")
    selected = max(inputs, key=lambda entry: entry["size"])
    view = root.find("view")
    if view is None:
        raise SourceUnavailable("Panorama besitzt keine ursprünglichen Kameraeinstellungen")
    mode = panorama_number(view.get("fovmode", "0"), 0, 3)
    if int(mode) != mode:
        raise SourceUnavailable("Panorama besitzt keinen gültigen ursprünglichen Bildwinkelmodus")
    camera = {}
    for name in ["start", "min", "max"]:
        element = view.find(name)
        if element is None:
            raise SourceUnavailable("Panorama besitzt keine vollständigen Kamera- und Zoomgrenzen")
        camera[name] = {
            "pan": panorama_number(element.get("pan"), -360, 360),
            "tilt": panorama_number(element.get("tilt"), -90, 90),
            "fov": panorama_number(element.get("fov"), 1, 180),
        }
    for name in ["tilt", "fov"]:
        if not camera["min"][name] <= camera["start"][name] <= camera["max"][name]:
            raise SourceUnavailable("Panorama besitzt widersprüchliche Kamera- oder Zoomgrenzen")
    hotspots = []
    for element in root.findall("./hotspots/hotspot"):
        target = element.get("url", "")
        hotspots.append(
            {
                "attributes": dict(element.attrib),
                "pan": panorama_number(element.get("pan"), -360, 360),
                "tilt": panorama_number(element.get("tilt"), -90, 90),
                "scene": panorama_config_address(url, target) if target else None,
            }
        )
    supported = {"view", "autorotate", "input", "altinput", "userdata", "control", "hotspots"}
    unsupported = [
        element.tag for element in root if element.tag not in supported and (element.attrib or list(element) or (element.text or "").strip())
    ]
    metadata = {name: dict(element.attrib) if (element := root.find(name)) is not None else {} for name in ["userdata", "control", "autorotate"]}
    return {
        "url": url,
        "sha256": hashlib.sha256(content).hexdigest(),
        "camera": camera,
        "fov_mode": int(mode),
        "inputs": inputs,
        "faces": selected["faces"],
        "face_size": selected["size"],
        "tile_scale": selected["scale"],
        "hotspots": hotspots,
        "unsupported_nodes": unsupported,
        **metadata,
    }
