import hashlib

from app.build_artifact_records import artifact_records
from app.media_process import MediaUnavailable
from app.source_download_migrations import recovered_download_valid
from app.source_function_inventory import inventory_digest


def captured_download(progress, url):
    archive = progress.state.get("original_download_information", {})
    if archive.get("policy") != 1 or archive.get("source_sha256") != inventory_digest(progress.state["source"]):
        return None
    saved = archive.get("downloads", {}).get(url)
    if not saved:
        return None
    metadata = saved["metadata"]
    if not recovered_download_valid(metadata, url):
        raise MediaUnavailable("Gesicherte Download-Ersetzung besitzt keinen gültigen Herkunftsnachweis")
    row = next(
        iter(artifact_records("resources", progress.build_id, source_sha256=archive["source_sha256"], resource_key=saved["resource_key"])), None
    )
    if row is None or row.sha256 != metadata["sha256"] or hashlib.sha256(row.content).hexdigest() != row.sha256:
        raise MediaUnavailable("Gesicherter Originaldownload fehlt oder wurde verändert")
    if (
        row.size != len(row.content)
        or row.content_type != saved.get("archive_content_type", metadata["content_type"])
        or row.final_url != metadata["final_url"]
    ):
        raise MediaUnavailable("Gesicherter Originaldownload widerspricht seiner Herkunft")
    return metadata, row.content


def original_download_materials(progress):
    values = progress.state.get("original_download_information", {}).get("downloads", {})
    return [
        {"url": url, "metadata": result[0], "bytes": len(result[1]), "resource_key": values[url]["resource_key"]}
        for url in sorted(values)
        if (result := captured_download(progress, url)) is not None
    ] + list(unavailable_original_downloads(progress.state).values())


def unavailable_original_downloads(state):
    archive = state.get("original_download_information", {})
    if archive.get("policy") != 1 or archive.get("source_sha256") != inventory_digest(state.get("source", {})):
        return {}
    return archive.get("unavailable", {})
