from app.source_function_inventory import inventory_digest
from app.source_image_variant_candidates import larger_image_candidate, named_image_dimensions, named_image_groups
from app.source_image_variant_evidence import assess_variant_record, validate_variant_record, variant_identity, variant_program_sha256


def named_variants_ready(review):
    state = review.get("source_image_variants", {})
    if review.get("source_image_variant_policy") != 1 or state.get("policy") != 1 or state.get("program_sha256") != variant_program_sha256():
        return False
    for key, record in state.get("records", {}).items():
        identity = record["identity"]
        if key != inventory_digest(identity) or identity.get("program_sha256") != state["program_sha256"]:
            return False
        validate_variant_record(record, identity)
    return True


def prepare_named_image_variants(progress, assets, aliases):
    program = variant_program_sha256()
    prior = progress.state.get("source_image_variants", {})
    records = dict(prior.get("records", {})) if prior.get("policy") == 1 and prior.get("program_sha256") == program else {}
    state = {"policy": 1, "program_sha256": program, "records": records}
    retained = {asset.source_url: asset for asset in assets}
    aliases = {url: list(values) for url, values in aliases.items()}
    dimensions = named_image_dimensions(assets)
    progress.save("SOURCE_VARIANTS", source_image_variants=state)
    for group in named_image_groups(assets):
        ordered = sorted(group, key=lambda asset: dimensions.get(asset.source_url, (0, 0))[0], reverse=True)
        for candidate in ordered:
            if candidate.source_url not in retained:
                continue
            for original in ordered:
                if original.source_url not in retained or not larger_image_candidate(original, candidate, dimensions):
                    continue
                identity = variant_identity(original, candidate)
                key = inventory_digest(identity)
                record = records.get(key)
                if record is None:
                    record = assess_variant_record(progress, original, candidate, identity)
                    progress.verify()
                    records[key] = record
                    progress.save("SOURCE_VARIANTS", source_image_variants={**state, "records": dict(records)})
                if validate_variant_record(record, identity):
                    incoming = [original.source_url, *aliases.pop(original.source_url, [])]
                    aliases[candidate.source_url] = list(dict.fromkeys([*aliases.get(candidate.source_url, []), *incoming]))
                    del retained[original.source_url]
    progress.save("VARIANTS_READY", source_image_variants=state)
    return list(retained.values()), aliases
