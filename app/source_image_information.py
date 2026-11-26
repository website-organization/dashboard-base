import hashlib

from sqlalchemy import select

from app.agent_errors import CodexExecutionError
from app.database import database
from app.image_information_protocol import image_information_result
from app.image_quality_cli import image_quality_call
from app.media_process import MediaUnavailable
from app.models import WebsiteBuild, WebsiteImageQuality
from app.source_information_conflict import ImageInformationConflict, clear_information_findings
from app.source_information_reading import independently_read_information

source_information_policy = 1007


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


def source_image_information(progress, assets, requested, aliases, text_only=False):
    if not assets:
        return {}
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    cached = database.session.scalars(
        select(WebsiteImageQuality).where(WebsiteImageQuality.customer_id == customer_id, WebsiteImageQuality.policy == source_information_policy)
    ).all()
    cached = {record.source_sha256: record for record in cached}
    selected = [asset for asset in assets if asset.source_sha256 in cached or requested & {asset.source_url, *aliases.get(asset.source_url, [])}]
    if not selected:
        return {}
    progress.verify()
    records, pending = {}, []
    for asset in selected:
        if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise MediaUnavailable("Original-Informationsbild fehlt oder wurde vor der Faktenübernahme verändert")
        digest = asset.source_sha256
        if digest in records or any(entry.source_sha256 == digest for entry in pending):
            continue
        record = cached.get(digest)
        if record:
            records[digest] = image_information_result({"images": {digest: record.assessment}}, [digest])[digest]
        else:
            pending.append(asset)

    def retain(information):
        for digest, assessment in information.items():
            progress.verify(lock=True)
            database.session.add(
                WebsiteImageQuality(customer_id=customer_id, source_sha256=digest, policy=source_information_policy, assessment=assessment)
            )
            database.session.commit()
            records[digest] = assessment
        clear_information_findings(progress, records)

    clear_information_findings(progress, records)
    while pending:
        batch, pending = pending[:2], pending[2:]
        progress.verify()
        try:
            information = independently_read_information(progress, batch, image_quality_call, text_only=text_only)
        except ImageInformationConflict as error:
            retain(error.confirmed)
            raise
        if information is None:
            return {}
        retain(information)
    if any(item["uncertain"] for item in records.values()):
        raise MediaUnavailable("Original-Bildinformationen sind noch nicht vollständig und sicher lesbar")
    return {asset.source_url: {"source_sha256": asset.source_sha256, **records[asset.source_sha256]} for asset in selected}
