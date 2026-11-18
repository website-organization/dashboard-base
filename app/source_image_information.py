import hashlib

from app.agent_errors import CodexExecutionError
from app.database import database
from app.image_information_protocol import image_information_result, image_information_schema, original_image_information_prompt
from app.image_quality_cli import image_quality_call
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild, WebsiteImageQuality

source_information_policy = 1004


def informative_original_urls(source):
    return {item["url"] for page in source["pages"] for item in page.get("media", []) if item.get("kind") == "panorama-content"}


def source_information_ready(state):
    required = informative_original_urls(state["source"])
    if not required:
        return True
    if state.get("source_information_policy") != source_information_policy:
        return False
    covered = set()
    for entry in state.get("media_library", []):
        facts = entry.get("source_information")
        if not isinstance(facts, dict) or set(facts) != {"source_sha256", "kind", "texts", "uncertain"}:
            continue
        digest = facts["source_sha256"]
        if not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            return False
        try:
            information = image_information_result({"images": {digest: {key: facts[key] for key in ["kind", "texts", "uncertain"]}}}, [digest])
        except CodexExecutionError:
            return False
        if information[digest]["uncertain"]:
            return False
        covered.update({entry["url"], *entry.get("source_urls", [])})
    return required <= covered


def source_image_information(progress, assets, requested, aliases):
    selected = [asset for asset in assets if requested & {asset.source_url, *aliases.get(asset.source_url, [])}]
    if not selected:
        return {}
    progress.verify()
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    records, pending = {}, []
    for asset in selected:
        if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise MediaUnavailable("Original-Informationsbild fehlt oder wurde vor der Faktenübernahme verändert")
        digest = asset.source_sha256
        if digest in records or any(entry.source_sha256 == digest for entry in pending):
            continue
        record = database.session.get(WebsiteImageQuality, (customer_id, digest, source_information_policy))
        if record:
            records[digest] = image_information_result({"images": {digest: record.assessment}}, [digest])[digest]
        else:
            pending.append(asset)
    while pending:
        batch, pending = pending[:2], pending[2:]
        progress.verify()
        digests = [asset.source_sha256 for asset in batch]
        metadata = [{"source_sha256": asset.source_sha256, "url": asset.source_url} for asset in batch]
        prompt = original_image_information_prompt(metadata)
        value = image_quality_call([asset.content for asset in batch], prompt, image_information_schema(digests))
        information = image_information_result(value, digests)
        for digest, assessment in information.items():
            progress.verify(lock=True)
            database.session.add(
                WebsiteImageQuality(customer_id=customer_id, source_sha256=digest, policy=source_information_policy, assessment=assessment)
            )
            database.session.commit()
            records[digest] = assessment
    if any(item["uncertain"] for item in records.values()):
        raise MediaUnavailable("Original-Bildinformationen sind noch nicht vollständig und sicher lesbar")
    return {asset.source_url: {"source_sha256": asset.source_sha256, **records[asset.source_sha256]} for asset in selected}
