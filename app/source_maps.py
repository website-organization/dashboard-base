import hashlib
import math
import re
from urllib.parse import parse_qs, urlencode, urlsplit

number = r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?"
position = re.compile(r"new\s+google\.maps\.LatLng\(\s*(" + number + r")\s*,\s*(" + number + r")\s*\)")
container = re.compile(r"new\s+google\.maps\.Map\(\s*document\.getElementById\([\"\']([A-Za-z_][A-Za-z0-9_-]*)[\"\']\)")


def coordinate_text(value):
    return format(value, ".12f").rstrip("0").rstrip(".") if value else "0"


def location_urls(latitude, longitude):
    marker = coordinate_text(latitude) + "," + coordinate_text(longitude)
    bounds = [longitude - 0.01, latitude - 0.006, longitude + 0.01, latitude + 0.006]
    box = ",".join(coordinate_text(round(value, 6)) for value in bounds)
    return {
        "frame_url": "https://www.openstreetmap.org/export/embed.html?" + urlencode({"bbox": box, "layer": "mapnik", "marker": marker}),
        "route_url": "https://www.google.com/maps/dir/?" + urlencode({"api": "1", "destination": marker}),
    }


def original_maps(page):
    dependencies = [
        (index, urlsplit(entry["url"]))
        for index, entry in enumerate(page.get("scripts", []))
        if entry.get("url") and urlsplit(entry["url"]).hostname in {"maps.google.com", "maps.googleapis.com"}
    ]
    if urlsplit(page.get("url", "")).scheme != "https" or len(dependencies) != 1:
        return []
    dependency_index, dependency = dependencies[0]
    if (dependency.scheme, dependency.path) != ("http", "/maps/api/js"):
        return []
    result = []
    for index, script in enumerate(page.get("scripts", [])):
        text = script.get("text")
        if script.get("url") or not isinstance(text, str):
            continue
        nodes, coordinates = container.findall(text), position.findall(text)
        if len(nodes) != 1 or len(coordinates) != 2 or coordinates[0] != coordinates[1] or text.count("new google.maps.Marker(") != 1:
            continue
        latitude, longitude = map(float, coordinates[0])
        if not math.isfinite(latitude) or not math.isfinite(longitude) or abs(latitude) > 85 or abs(longitude) > 179.98:
            continue
        matches = [entry for entry in page.get("interactive_elements", []) if entry.get("attributes", {}).get("id") == nodes[0]]
        if len(matches) != 1:
            continue
        result.append(
            {
                "script_index": index,
                "dependency_index": dependency_index,
                "container_id": nodes[0],
                "latitude": latitude,
                "longitude": longitude,
                "original_script_sha256": hashlib.sha256(text.encode()).hexdigest(),
                "original_runtime": "UNVERIFIED_CONFIGURATION_ONLY",
                **location_urls(latitude, longitude),
            }
        )
    return result


def map_route_urls(source):
    return {entry["route_url"] for page in source["pages"] for entry in original_maps(page)}


def map_frame_url(value):
    if not isinstance(value, str) or len(value) > 512:
        return False
    try:
        address = urlsplit(value)
        query = parse_qs(address.query, keep_blank_values=True)
        if (address.scheme, address.netloc, address.path, address.fragment) != ("https", "www.openstreetmap.org", "/export/embed.html", ""):
            return False
        if set(query) != {"bbox", "layer", "marker"} or any(len(values) != 1 for values in query.values()) or query["layer"] != ["mapnik"]:
            return False
        latitude, longitude = map(float, query["marker"][0].split(","))
        if not math.isfinite(latitude) or not math.isfinite(longitude) or abs(latitude) > 85 or abs(longitude) > 179.98:
            return False
        return value == location_urls(latitude, longitude)["frame_url"]
    except (ValueError, OverflowError):
        return False
