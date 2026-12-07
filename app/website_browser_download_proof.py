from app.build_artifact_files import write_artifact_file
from app.download_proof_contract import validate_download_structure
from app.download_received import read_download_proof


def inspect_download_receipt(view, program, passed, used):
    cases = {case["id"] for case in program["cases"] if view["width"] in case["widths"]}
    contracts = {(entry["case_id"], entry["id"]): entry for entry in program.get("downloads", []) if entry["case_id"] in cases}
    downloads = view.get("downloads", [])
    if not isinstance(downloads, list):
        raise ValueError("Downloadnachweise der aktuellen Browseransicht fehlen")
    recorded = set()
    for entry in downloads:
        if not isinstance(entry, dict):
            raise ValueError("Download benötigt seinen tatsächlichen strukturierten Nachweis")
        key = entry.get("case_id"), entry.get("id")
        if key not in contracts or key in recorded:
            raise ValueError("Download gehört nicht eindeutig zum aktuellen Mapping und Browserfall")
        recorded.add(key)
        validate_download_structure(entry, contracts[key], sequence_limit=None, compare=passed)
        if entry["file"] in used:
            raise ValueError("Download-Datei wurde für mehrere aktuelle Browseraktionen wiederverwendet")
        used.add(entry["file"])
    if passed and recorded != set(contracts):
        raise ValueError("Erfolgreiche Vorschauprüfung benötigt jeden tatsächlichen Originaldownload")


def retain_browser_downloads(workspace, page, task, checked):
    destination = workspace.root.parent / "belege" / task["id"]
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    for view in page["proof"]["views"]:
        for entry in view.get("downloads", []):
            content = read_download_proof(task, view["width"], entry, checked, sequence_limit=None, return_content=True)
            write_artifact_file(destination / entry["file"], content)
