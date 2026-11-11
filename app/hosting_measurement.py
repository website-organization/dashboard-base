import ipaddress
import json
import math
import os
import re
import stat
from datetime import UTC, datetime, timedelta

from app.hosting_paths import metrics_location
from app.hosting_resources import validate_resources


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Hosting-Messung enthält doppelte Felder")
    return result


def validate_measurement(value, server):
    expected = {"version", "server_id", "ipv4", "observed_at", "boot_id", "uptime_seconds", "total_bytes", "used_bytes", "free_bytes"}
    if isinstance(value, dict) and value.get("version") == 2:
        expected.add("resources")
    if not isinstance(value, dict) or set(value) != expected | {"website_count", "websites", "network"}:
        raise ValueError("Hosting-Messung ist unvollständig")
    if type(value["version"]) is not int or value["version"] not in {1, 2} or value["server_id"] != server.id or value["ipv4"] != server.ipv4:
        raise ValueError("Hosting-Messung gehört nicht zum konfigurierten Server")
    if str(ipaddress.IPv4Address(value["ipv4"])) != value["ipv4"] or not ipaddress.ip_address(value["ipv4"]).is_global:
        raise ValueError("Hosting-Messung hat keine öffentliche Server-Adresse")
    for name in ["total_bytes", "used_bytes", "free_bytes", "website_count"]:
        if type(value[name]) is not int or not 0 <= value[name] <= 9223372036854775807:
            raise ValueError("Hosting-Messung enthält ungültige Mengen")
    if value["total_bytes"] == 0 or value["used_bytes"] + value["free_bytes"] > value["total_bytes"]:
        raise ValueError("Dateisystem-Messung ist widersprüchlich")
    observed = datetime.fromisoformat(value["observed_at"])
    if observed.tzinfo is None or not datetime.now(UTC) - timedelta(seconds=120) <= observed <= datetime.now(UTC) + timedelta(seconds=5):
        raise ValueError("Hosting-Messung ist veraltet oder liegt in der Zukunft")
    if not isinstance(value["boot_id"], str) or not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", value["boot_id"]):
        raise ValueError("Hosting-Messung hat keine eindeutige Boot-Kennung")
    if type(value["uptime_seconds"]) not in {int, float} or not math.isfinite(value["uptime_seconds"]) or value["uptime_seconds"] <= 0:
        raise ValueError("Hosting-Messung enthält keine monotone Laufzeit")
    websites = value["websites"]
    if not isinstance(websites, dict) or len(websites) != value["website_count"] or len(websites) > 10000:
        raise ValueError("Website-Zahl widerspricht dem tatsächlich gemessenen Inventar")
    for slug, site in websites.items():
        if not isinstance(slug, str) or len(slug) > 80 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError("Gemessener Website-Slug ist ungültig")
        if not isinstance(site, dict) or set(site) != {"releases"} or not isinstance(site["releases"], list) or not site["releases"]:
            raise ValueError("Gemessene Website hat keine nachgewiesene Veröffentlichung")
        if len(site["releases"]) > 10000 or any(
            not isinstance(release, str) or not re.fullmatch(r"[0-9]{12}-[a-f0-9]{40}", release) for release in site["releases"]
        ):
            raise ValueError("Gemessene Website-Versionen sind ungültig")
    network = value["network"]
    if not isinstance(network, dict) or set(network) != {"interfaces", "rx_bytes", "tx_bytes"}:
        raise ValueError("Netzwerkmessung fehlt")
    if any(type(network[name]) is not int or not 0 <= network[name] < 2**64 for name in ["rx_bytes", "tx_bytes"]):
        raise ValueError("Netzwerkzähler sind ungültig")
    if (
        not isinstance(network["interfaces"], list)
        or not 1 <= len(network["interfaces"]) <= 32
        or any(not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,15}", name) or name == "lo" for name in network["interfaces"])
    ):
        raise ValueError("Externe Netzwerkschnittstelle fehlt")
    if value["version"] == 2:
        validate_resources(value["resources"])
    return observed


def read_measurement(server):
    path, expected_uid = metrics_location(server)
    if type(expected_uid) is not int or path.parent.is_symlink():
        raise ValueError("Vertrauenswürdige Hosting-Anbindung fehlt")
    parent = path.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != expected_uid or parent.st_mode & 0o022:
        raise ValueError("Hosting-Messung hat kein geschütztes Verzeichnis")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != expected_uid or metadata.st_mode & 0o022 or metadata.st_size > 4 * 1024 * 1024:
            raise ValueError("Hosting-Messung hat ungültige Dateirechte oder Größe")
        with os.fdopen(descriptor, "r") as source:
            descriptor = None
            value = json.load(source, object_pairs_hook=unique_object)
        return value, validate_measurement(value, server)
    finally:
        if descriptor is not None:
            os.close(descriptor)
