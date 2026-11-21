from app.source_cms_variants import recovered_quality_urls
from app.source_function_inventory import inventory_digest
from app.source_image_variant_candidates import larger_image_candidate, named_image_dimensions, named_image_groups
from app.source_image_variant_evidence import assess_variant_record, validate_variant_record, variant_identity, variant_program_sha256
from app.source_variant_reuse import merge_proven_variant, restore_proven_variants, variant_byte_pair


def named_variants_ready(review):
    state = review.get("source_image_variants", {})
    if review.get("source_image_variant_policy") != 1 or state.get("policy") != 2 or state.get("program_sha256") != variant_program_sha256():
        return False
    for key, record in state.get("records", {}).items():
        identity = record["identity"]
        if key != inventory_digest(identity) or identity.get("program_sha256") != state["program_sha256"]:
            return False
        validate_variant_record(record, identity)
    return True


def prepare_named_image_variants(progress, assets, aliases, required=None, measured_originals=()):
    program = variant_program_sha256()
    prior = progress.state.get("source_image_variants", {})
    records = dict(prior.get("records", {})) if prior.get("policy") in {1, 2} and prior.get("program_sha256") == program else {}
    state = {"policy": 2, "program_sha256": program, "records": records}
    initial_aliases = aliases
    available = {asset.source_url: asset for asset in assets}
    cms_candidates = recovered_quality_urls(progress.state)
    dimensions = named_image_dimensions(assets, cms_candidates)
    retained, aliases, proven, rejected = restore_proven_variants(assets, initial_aliases, records, dimensions, measured_originals)
    progress.save("SOURCE_VARIANTS", source_image_variants=state)
    for group in named_image_groups(assets, cms_candidates):
        ordered = sorted(group, key=lambda asset: dimensions.get(asset.source_url, (0, 0))[0], reverse=True)
        for original in reversed(ordered):
            if original.source_url not in retained or original.source_url in measured_originals:
                continue
            for candidate in ordered:
                if candidate.source_url not in retained or not larger_image_candidate(original, candidate, dimensions):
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
                    if variant_byte_pair(record) not in rejected:
                        proven[(original.source_url, candidate.source_url)] = record
                        if merge_proven_variant(original.source_url, candidate.source_url, available, retained, aliases, proven):
                            break
                else:
                    rejected.add(variant_byte_pair(record))
    retained, aliases, _, _ = restore_proven_variants(assets, initial_aliases, records, dimensions, measured_originals)
    if required is not None:
        required = set(required)
        retained = {url: asset for url, asset in retained.items() if required & {url, *aliases.get(url, [])}}
    progress.save("VARIANTS_READY", source_image_variants=state)
    return list(retained.values()), aliases
