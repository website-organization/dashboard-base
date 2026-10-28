import re

from app.domain_names import domain_hostname
from app.hosting_record import valid_hosting_capacity


def valid_domain_artifact(value):
    return bool(
        isinstance(value, dict)
        and set(value) == {"slug", "commit", "sequence", "source_tree", "archive_sha256"}
        and isinstance(value["slug"], str)
        and len(value["slug"]) <= 80
        and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value["slug"])
        and type(value["sequence"]) is int
        and 0 <= value["sequence"] <= 999999999999
        and all(isinstance(value[key], str) and re.fullmatch(r"[0-9a-f]{40}", value[key]) for key in ["commit", "source_tree"])
        and isinstance(value["archive_sha256"], str)
        and re.fullmatch(r"[0-9a-f]{64}", value["archive_sha256"])
    )


def valid_domain_record(record, *, legacy=False):
    fields = {"version", "generation", "hostname", "enabled"}
    if isinstance(record, dict) and record.get("version") in {2, 3}:
        fields |= {"artifact"}
    if isinstance(record, dict) and record.get("version") == 3:
        fields |= {"server_id", "capacity"}
    if (
        not isinstance(record, dict)
        or type(record.get("version")) is not int
        or record["version"] not in ({1, 2, 3} if legacy else {2, 3})
        or set(record) != fields
        or type(record["generation"]) is not int
        or not 1 <= record["generation"] <= 9223372036854775807
        or type(record["enabled"]) is not bool
    ):
        return False
    try:
        if domain_hostname(record["hostname"]) != record["hostname"]:
            return False
    except ValueError:
        return False
    if record["version"] == 3 and (
        not isinstance(record["server_id"], str)
        or not re.fullmatch(r"server[1-9][0-9]{0,25}", record["server_id"])
        or (not valid_hosting_capacity(record["capacity"]) if record["enabled"] else record["capacity"] is not None)
        or record["enabled"]
        and record["capacity"]["generation"] != record["generation"]
    ):
        return False
    if not legacy and record["version"] == 2 and record["enabled"]:
        return False
    return record["version"] == 1 or (valid_domain_artifact(record["artifact"]) if record["enabled"] else record["artifact"] is None)
