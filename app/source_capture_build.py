from tempfile import TemporaryDirectory

from app.source_function_inventory import source_function_inventory
from app.source_snapshot import store_source_snapshot


def prepare_source_capture(progress, workspace, repository, directory, collect):
    progress.verify()
    progress.save("SOURCE_CAPTURE")
    with TemporaryDirectory(prefix="original-source-", dir=directory) as archive:
        source = collect(progress.brief["source_url"], archive_directory=archive)
        progress.verify(lock=True)
        progress.save("SOURCE_INVENTORY", source=source, original_dependencies=[])
        snapshot = store_source_snapshot(progress.build_id, source, archive)
    progress.save(
        "SOURCE_READY",
        source=source,
        original_snapshot=snapshot,
        base_fingerprint=workspace.fingerprint(),
        base_sha=repository.git("rev-parse", "HEAD"),
        base_names=list(workspace.inventory()),
        generation_strategy="SOURCE_REFERENCES",
        generation_batch_policy=2,
        text_section_policy=2,
        generation_next_page=0,
        source_presentation_policy=1,
    )
    if source_function_inventory(source)["capture_complete"]:
        progress.save("SOURCE_INDEX_READY")
    if any(page.get("embedded_maps") for page in source["pages"]):
        progress.save("SOURCE_MAPS_READY")
