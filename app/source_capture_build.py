from app.build_artifact_files import artifact_directory
from app.build_artifact_layout import phase_artifact_directory
from app.source_capture_archive import private_capture_directory
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_snapshot import store_source_snapshot


def prepare_source_capture(progress, workspace, repository, directory, collect):
    progress.verify()
    progress.save("SOURCE_CAPTURE")
    archive = phase_artifact_directory(artifact_directory(progress.build_id), progress.state.get("pipeline", {}).get("round", 1), 1)
    archive.mkdir(mode=0o700, exist_ok=True)
    private_capture_directory(archive)
    source = collect(progress.brief["source_url"], archive_directory=archive)
    progress.verify(lock=True)
    previous_source = progress.state.get("source")
    dependencies = progress.state.get("original_dependencies", []) if inventory_digest(previous_source) == inventory_digest(source) else []
    progress.save("SOURCE_INVENTORY", source=source, original_dependencies=dependencies)
    snapshot = store_source_snapshot(progress.build_id, source, archive)
    progress.save(
        "SOURCE_READY",
        source=source,
        original_snapshot=snapshot,
        original_initial_snapshot=progress.state.get("original_initial_snapshot", snapshot),
        base_fingerprint=progress.state.get("base_fingerprint") or workspace.fingerprint(),
        base_sha=progress.state.get("base_sha") or (None if getattr(repository, "independent", False) else repository.git("rev-parse", "HEAD")),
        base_names=progress.state.get("base_names", list(workspace.inventory())),
        generation_strategy="SOURCE_REFERENCES",
        generation_batch_policy=2,
        text_section_policy=3,
        text_constant_policy=1,
        generation_next_page=progress.state.get("generation_next_page", 0),
        source_presentation_policy=1,
    )
    if source_function_inventory(source)["capture_complete"]:
        progress.save("SOURCE_INDEX_READY")
    if any(page.get("embedded_maps") for page in source["pages"]):
        progress.save("SOURCE_MAPS_READY")
