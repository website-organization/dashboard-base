import re


def valid_hosting_capacity(value):
    common = {"generation", "reservation_id", "artifact_bytes", "reserved_bytes", "server_version", "authorization"}
    legacy = {"disk_limit_bytes", "site_limit"}
    if not isinstance(value, dict) or set(value) not in [common | legacy, common | {"policy_version"}]:
        return False
    if any(type(value[key]) is not int or not 1 <= value[key] <= 9007199254740991 for key in set(value) - {"authorization"}):
        return False
    if "policy_version" in value and value["policy_version"] != 2 or "site_limit" in value and value["site_limit"] > 10000:
        return False
    return bool(
        value["artifact_bytes"] <= 256 * 1024 * 1024
        and value["reserved_bytes"] >= 2 * value["artifact_bytes"] + 64 * 1024 * 1024
        and isinstance(value["authorization"], str)
        and re.fullmatch(r"[a-f0-9]{64}", value["authorization"])
    )
