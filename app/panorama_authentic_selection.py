from app.database import database
from app.media_process import MediaUnavailable
from app.panorama_quality_readings import source_panorama_assessment
from app.panorama_variant_assessment import assess_panorama_variant
from app.panorama_variant_candidates import panorama_variant_candidates
from app.panorama_variant_identity import panorama_variant_identity


def authentic_panorama_variants(progress, customer_id, entries, library, readings):
    assessments = {}
    for digest, values in readings.items():
        try:
            assessments[digest] = source_panorama_assessment(values)
        except MediaUnavailable:
            assessments[digest] = {"decision": "UNRESOLVED"}
    proposals = panorama_variant_candidates(progress.state["source"], entries, library, assessments)
    progress.save("PANORAMA_QUALITY", panorama_authentic_variants=proposals)
    selected, results = {}, []
    for proposal in proposals:
        identity, contents = panorama_variant_identity(customer_id, progress.state["source"], proposal, library)
        try:
            receipt = assess_panorama_variant(progress, customer_id, identity, contents)
        except MediaUnavailable:
            database.session.rollback()
            raise
        results.append({**proposal, **receipt})
        progress.save("PANORAMA_QUALITY", panorama_authentic_variants=results)
        if receipt["status"] != "APPROVED":
            continue
        for index, url in enumerate(proposal["source"]["faces"]):
            candidate_url = proposal["candidate"]["faces"][index]
            entry = entries[library[candidate_url]["source_sha256"]]
            selected[url] = {
                "entry": entry,
                "geometry": {"size": proposal["candidate"]["size"], "scale": proposal["candidate"]["scale"]},
                "readings": readings[entry["source_sha256"]],
                "receipt": {"identity": receipt["identity"], "assessment_sha256": receipt["assessment_sha256"], "face": index},
            }
    return selected
