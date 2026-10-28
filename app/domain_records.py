import re

from app.domain_names import domain_hostname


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
    if (
        not isinstance(record, dict)
        or type(record.get("version")) is not int
        or record["version"] not in ({1, 2} if legacy else {2})
        or set(record) != {"version", "generation", "hostname", "enabled"} | ({"artifact"} if record["version"] == 2 else set())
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
    return record["version"] == 1 or (valid_domain_artifact(record["artifact"]) if record["enabled"] else record["artifact"] is None)
