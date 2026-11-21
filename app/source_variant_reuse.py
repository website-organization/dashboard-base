from app.media_process import MediaUnavailable
from app.source_function_inventory import inventory_digest
from app.source_image_variant_candidates import larger_image_candidate
from app.source_image_variant_evidence import validate_variant_record, variant_identity, variant_program_sha256


def variant_byte_pair(record):
    identity = record["identity"]
    return identity["original_sha256"], identity["candidate_sha256"]


def merge_proven_variant(original, candidate, assets, retained, aliases, proven):
    if original not in retained or candidate not in retained:
        return False
    incoming = [original, *aliases.get(original, [])]
    if any(
        url in assets and (url, candidate) not in proven and not ((original, candidate) in proven and assets[url].sha256 == assets[original].sha256)
        for url in incoming
    ):
        return False
    aliases[candidate] = list(dict.fromkeys([*aliases.get(candidate, []), *incoming]))
    aliases.pop(original, None)
    del retained[original]
    return True


def restore_proven_variants(assets, aliases, records, dimensions, measured_originals=()):
    available = {asset.source_url: asset for asset in assets}
    confirmed, rejected = {}, set()
    for key, record in records.items():
        identity = record["identity"]
        if key != inventory_digest(identity) or identity.get("program_sha256") != variant_program_sha256():
            raise MediaUnavailable("Gesicherte Variantenwiederverwendung benötigt ihre aktuelle vollständige Eingabebindung")
        original, candidate = identity["original_url"], identity["candidate_url"]
        present = original in available and candidate in available
        expected = variant_identity(available[original], available[candidate]) if present else identity
        passed = validate_variant_record(record, expected)
        if not passed:
            rejected.add(variant_byte_pair(record))
        elif present and larger_image_candidate(available[original], available[candidate], dimensions):
            confirmed[(original, candidate)] = record
    confirmed = {pair: record for pair, record in confirmed.items() if variant_byte_pair(record) not in rejected}
    retained, aliases = dict(available), {url: list(values) for url, values in aliases.items()}
    order = sorted(confirmed, key=lambda pair: (dimensions[pair[0]][0], -dimensions[pair[1]][0], pair))
    for original, candidate in order:
        if original not in measured_originals:
            merge_proven_variant(original, candidate, available, retained, aliases, confirmed)
    return retained, aliases, confirmed, rejected
