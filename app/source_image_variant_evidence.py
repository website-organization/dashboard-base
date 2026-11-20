import hashlib
from types import SimpleNamespace

from app.image_comparison import validated_comparison_assessment
from app.image_information_protocol import image_information_result, image_information_schema, original_image_information_prompt
from app.image_quality_cli import image_quality_call
from app.media_process import MediaUnavailable
from app.source_function_inventory import inventory_digest
from app.source_information_reading import independently_read_information, matching_information
from app.source_variant_comparison import assess_variant_comparison, variant_comparison_program_sha256, variant_comparison_views

variant_enlargement_factors = (6, 8)


def variant_program_sha256():
    return inventory_digest(
        {
            "policy": 1,
            "comparison": variant_comparison_program_sha256(),
            "information": original_image_information_prompt([]),
            "schema": image_information_schema(["0" * 64]),
            "enlargement_factors": list(variant_enlargement_factors),
        }
    )


def variant_identity(original, candidate):
    values = {"policy": 1, "program_sha256": variant_program_sha256()}
    for name, asset in [("original", original), ("candidate", candidate)]:
        digest = hashlib.sha256(asset.content).hexdigest()
        if digest != asset.sha256:
            raise MediaUnavailable("Gesicherte Originalbildvariante wurde nach ihrer Erfassung verändert")
        values[name + "_url"], values[name + "_sha256"] = asset.source_url, digest
    values["comparison_image_sha256"] = [hashlib.sha256(content).hexdigest() for content in variant_comparison_views(original, candidate)]
    return values


def variant_information_matches(information, identity):
    original, candidate = identity["original_sha256"], identity["candidate_sha256"]
    parsed = image_information_result({"images": information}, [original, candidate])
    return matching_information({"original": parsed[original]}, {"original": parsed[candidate]})


def validate_variant_record(record, identity):
    fields = {"identity", "assessment", "information", "reason", "status", "sha256"}
    if not isinstance(record, dict) or set(record) != fields or record["identity"] != identity:
        raise MediaUnavailable("Originalbildvariante benötigt ihren vollständigen eigenen Nachweis")
    content = {key: value for key, value in record.items() if key != "sha256"}
    if inventory_digest(content) != record["sha256"]:
        raise MediaUnavailable("Gesicherter Originalvarianten-Nachweis wurde verändert")
    assessed = validated_comparison_assessment(record["assessment"])
    reason = record["reason"]
    if reason is not None and (not isinstance(reason, str) or not 0 < len(reason) <= 2000):
        raise MediaUnavailable("Originalvarianten-Nachweis besitzt keinen begrenzten Informationsbefund")
    information = record["information"]
    matched = variant_information_matches(information, identity) if information is not None else False
    if not assessed and (information is not None or reason is not None):
        raise MediaUnavailable("Abgewiesener Bildvergleich darf keine spätere Informationsfreigabe behaupten")
    if assessed and not matched and reason is None:
        raise MediaUnavailable("Originalvarianten-Nachweis benötigt den konkreten offenen Informationsbefund")
    expected = "PASSED" if assessed and matched and reason is None else "REJECTED"
    if record["status"] != expected:
        raise MediaUnavailable("Originalvarianten-Freigabe widerspricht ihren tatsächlichen Nachweisen")
    return expected == "PASSED"


def assess_variant_record(progress, original, candidate, identity):
    progress.verify()
    assessment = assess_variant_comparison(original, candidate)
    information, reason = None, None
    if validated_comparison_assessment(assessment):
        assets = [SimpleNamespace(source_url=asset.source_url, source_sha256=asset.sha256, content=asset.content) for asset in [original, candidate]]
        try:
            information = independently_read_information(progress, assets, image_quality_call, enlargement_factors=variant_enlargement_factors)
            if not variant_information_matches(information, identity):
                reason = "Unabhängige Original- und Variantenlesungen enthalten unterschiedliche Informationen"
        except MediaUnavailable as error:
            reason = str(error)[:2000]
    status = "PASSED" if information is not None and reason is None else "REJECTED"
    content = {"identity": identity, "assessment": assessment, "information": information, "reason": reason, "status": status}
    record = {**content, "sha256": inventory_digest(content)}
    validate_variant_record(record, identity)
    return record


def prepared_variant_evidence(review, entry):
    originals = set(entry.get("source_urls", []))
    evidence = []
    for record in review.get("source_image_variants", {}).get("records", {}).values():
        identity = record["identity"]
        if identity["candidate_url"] != entry["url"] or identity["original_url"] not in originals:
            continue
        if identity.get("program_sha256") != variant_program_sha256():
            raise MediaUnavailable("Nachbauplan benötigt den aktuellen Originalvarianten-Nachweis")
        if validate_variant_record(record, identity):
            evidence.append(record)
    return evidence
