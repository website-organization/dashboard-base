import re


def valid_hosting_capacity(value):
    fields = {"generation", "reservation_id", "artifact_bytes", "reserved_bytes", "disk_limit_bytes", "site_limit", "server_version", "authorization"}
    if not isinstance(value, dict) or set(value) != fields:
        return False
    if any(type(value[key]) is not int or not 1 <= value[key] <= 9007199254740991 for key in fields - {"authorization"}):
        return False
    return bool(
        value["artifact_bytes"] <= 256 * 1024 * 1024
        and value["reserved_bytes"] >= 2 * value["artifact_bytes"] + 64 * 1024 * 1024
        and value["site_limit"] <= 10000
        and isinstance(value["authorization"], str)
        and re.fullmatch(r"[a-f0-9]{64}", value["authorization"])
    )
