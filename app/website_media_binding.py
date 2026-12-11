import hashlib
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from app.build_artifact_files import read_artifact_file


def bind_media_results(tasks, records, workspace, library):
    result = [entry for entry in library if not entry.get("prepared_from")]
    bindings = []
    for task in tasks:
        record = records[task["id"]]
        approved = record.get("approved") if record.get("status") == "COMPLETED" else None
        if not approved:
            original = task["original"]["path"]
            original = original if original and (workspace.site / original).is_file() else ""
            bindings.append(
                {
                    "original_path": original,
                    "approved_path": original or None,
                    "orders": task["orders"],
                    "status": "ORIGINAL" if original else "UNAVAILABLE",
                    "reason": record.get("error") or task.get("skip_reason") or "Kein Bearbeitungsergebnis verfügbar",
                }
            )
            continue
        content = read_artifact_file(Path(approved["path"]), maximum=20 * 1024 * 1024)
        if hashlib.sha256(content).hexdigest() != approved["sha256"]:
            raise ValueError("Ausgewähltes Medium wurde nach der Auswahl verändert")
        path = "assets/prepared-" + approved["sha256"][:24] + Path(approved["path"]).suffix
        workspace.receive_media({path: content})
        entry = {
            **task["original"],
            "path": path,
            "sha256": approved["sha256"],
            "width": approved["width"],
            "height": approved["height"],
            "quality": "APPROVED_PREPARED",
            "source_urls": task["source_urls"],
            "prepared_from": task["original"]["path"] or "favicon",
            "review": approved.get("review"),
        }
        for field in ("original_display", "source_information", "source_content", "source_recovery"):
            entry.pop(field, None)
        result.append(entry)
        derivatives = {item["path"]: item for item in task.get("derivatives", [])}
        for original_path in task["original_paths"]:
            selected = path
            if original_path in derivatives:
                derivative = derivatives[original_path]
                with Image.open(BytesIO(content)) as image:
                    image = ImageOps.fit(image, (derivative["width"], derivative["height"]), method=Image.Resampling.LANCZOS)
                    output = BytesIO()
                    image.save(output, format="PNG")
                body = output.getvalue()
                digest = hashlib.sha256(body).hexdigest()
                selected = "assets/thumbnail-" + digest[:24] + ".png"
                workspace.receive_media({selected: body})
                result.append({**derivative, "path": selected, "sha256": digest, "prepared_from": original_path, "quality": "DERIVED"})
            bindings.append({"original_path": original_path, "approved_path": selected, "orders": task["orders"], "status": "PREPARED"})
    return result, bindings
