from copy import deepcopy
from io import BytesIO

from PIL import Image

from app.build_artifact_files import write_artifact_file
from app.panorama_snapshot import read_browser_snapshot_content
from app.website_browser_download_proof import retain_browser_downloads
from app.website_browser_failures import browser_page_failures
from app.website_browser_form_proof import attest_browser_forms
from app.website_browser_samples import browser_image_groups


def assess_browser_page(progress, workspace, state, target, context, checked):
    current = state["current"]
    page = state["pages"][current["page_id"]]
    attest_browser_forms(page, current, checked)
    retain_browser_downloads(workspace, page, current, checked)
    destination = workspace.root.parent / "belege" / current["id"]
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    captures = []
    for observed, references in browser_image_groups(page["proof"]):
        images = [read_browser_snapshot_content(current, observed["width"], image, checked, sequence_limit=None) for image in references]
        entries = []
        for image, content in zip(references, images, strict=True):
            viewport = observed.get("viewport") or {"width": observed["width"], "height": 1000}
            with Image.open(BytesIO(content)) as picture:
                if picture.size != (viewport["width"], viewport["height"]):
                    raise ValueError("Vorschau-Bildbeleg besitzt nicht seine tatsächliche Desktop- oder Mobilfläche")
            write_artifact_file(destination / image["file"], content)
            entries.append({**image, "path": (destination / image["file"]).relative_to(workspace.directory).as_posix()})
        captures.append({"observed": observed, "images": entries})
    findings, execution = browser_page_failures(page, current["page_id"])
    status = "FAILED" if findings else "BLOCKED" if execution else "PASSED"
    page.update(status=status, findings=findings, execution_errors=execution, captures=captures, complete=True)
    state["current"] = None
    progress.save("ITERATION_BROWSER_ASSESSED", iteration_browser=deepcopy(state))
    return page
