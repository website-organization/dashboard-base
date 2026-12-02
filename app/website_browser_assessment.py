from copy import deepcopy
from io import BytesIO
from uuid import uuid4

from PIL import Image

from app.agent_assessment import assess_source_functions
from app.build_artifact_files import write_artifact_file
from app.panorama_snapshot import read_browser_snapshot_content
from app.website_browser_download_proof import retain_browser_downloads
from app.website_browser_form_proof import attest_browser_forms
from app.website_inspection_schema import inspection_schema
from app.website_planning_validation import validate_schema

browser_assessment_instructions = (
    "Bewerte ausschließlich den aktuellen Seitenplan und die tatsächlichen Playwright-Belege der aktuellen Schleife. "
    "Prüfe, ob die Seitenpläne korrekt umgesetzt sind. Ab Schleife 2 bewerte ausschließlich die aktuellen Anweisungen und Phasenergebnisse. "
    "Die Bilder stammen aus der aktuellen laufenden Vorschau. Inspiziere jedes übergebene Bild tatsächlich. "
    "Vergleiche sichtbare Inhalte, Abschnitte, Layout und Bedienzustände mit ihren Vorgaben. "
    "Teilbilder zeigen nur den ausgewiesenen Ausschnitt; melde außerhalb dieses Ausschnitts liegende Bereiche nicht als fehlend. "
    "Prüfe zusätzlich, ob die ausgeführten Assertions die behauptete Abdeckung wirklich belegen. Ein erfolgreich angeklicktes Element "
    "beweist allein keine korrekte Funktion. Dokumentiere jede Abweichung und ihr erwartetes Ergebnis. "
    "Übernimm keine unbelegten Erfolgsaussagen des Website-Codes. Ändere keine Anforderungen und keine Dateien."
)


def browser_image_groups(proof):
    for view in proof["views"]:
        presentation = view["presentation"]
        if presentation:
            if presentation["viewport_height"] != 1000 or presentation["path"] != proof["path"]:
                raise ValueError("Seitenbilder gehören nicht zur tatsächlichen Vorschauansicht")
            height, reached = presentation["height"], 0
            for tile in presentation["tiles"]:
                top = tile["top"]
                if type(top) is not int or not 0 <= top <= reached or top + 1000 > height:
                    raise ValueError("Seitenbilder enthalten fehlende oder widersprüchliche Ausschnitte")
                reached = max(reached, top + 1000)
            if reached != height:
                raise ValueError("Seitenbilder zeigen nicht die vollständige aktuelle Vorschauseite")
            tiles = presentation["tiles"]
            for start in range(0, len(tiles), 8):
                group = tiles[start : start + 8]
                yield {"width": view["width"], "path": proof["path"], "height": height, "tiles": group}, [tile["image"] for tile in group]
        for entry in view["cases"]:
            if entry["image"]:
                observed = {"width": view["width"], "case": entry["result"], "text": entry["text"], "viewport": entry["viewport"]}
                yield observed, [entry["image"]]


def assess_browser_page(progress, workspace, state, target, context, checked):
    current = state["current"]
    page = state["pages"][current["page_id"]]
    attest_browser_forms(page, current, checked)
    retain_browser_downloads(workspace, page, current, checked)
    page.setdefault("reviews", [])
    destination = workspace.root.parent / "belege" / current["id"]
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    for index, (observed, references) in enumerate(browser_image_groups(page["proof"])):
        if index < len(page["reviews"]):
            continue
        images = [read_browser_snapshot_content(current, observed["width"], image, checked, sequence_limit=None) for image in references]
        for image, content in zip(references, images, strict=True):
            viewport = observed.get("viewport") or {"width": observed["width"], "height": 1000}
            with Image.open(BytesIO(content)) as picture:
                if picture.size != (viewport["width"], viewport["height"]):
                    raise ValueError("Vorschau-Bildbeleg besitzt nicht seine tatsächliche Desktop- oder Mobilfläche")
            write_artifact_file(destination / image["file"], content)
        prompt = {
            "instructions": browser_assessment_instructions,
            "context": context,
            "target": target,
            "program": page["program"],
            "observed": observed,
            "inherited": [],
            "required_image_inspection": True,
        }
        result = assess_source_functions(prompt, inspection_schema(), images, document_input=True)
        validate_schema(result, inspection_schema())
        if result["resolutions"]:
            raise ValueError("Bildprüfung darf keine nicht vorliegenden geerbten Befunde erledigen")
        if result["status"] == "FAILED" and not result["findings"]:
            result["findings"].append({"problem": result["evidence"], "evidence": result["evidence"], "expected": "Seitenplan korrekt umsetzen"})
        result["captures"] = [{**image, "path": (destination / image["file"]).relative_to(workspace.directory).as_posix()} for image in references]
        page["reviews"].append(result)
        progress.save("ITERATION_BROWSER_ASSESSMENT", iteration_browser=deepcopy(state))
    findings = [
        {"id": uuid4().hex, "status": "OPEN", "path": target["page"]["path"], **finding}
        for review in page["reviews"]
        for finding in review["findings"]
    ]
    if page["proof"]["status"] != "PASSED":
        findings.append(
            {
                "id": uuid4().hex,
                "status": "OPEN",
                "path": target["page"]["path"],
                "problem": "Playwright-Prüfung fehlgeschlagen",
                "evidence": page["proof"]["error"] or "Unvollständige Browserbelege",
                "expected": "Alle Seitenplanfunktionen müssen auf der tatsächlichen Vorschau funktionieren",
            }
        )
    page.update(status="FAILED" if findings else "PASSED", findings=findings, complete=True)
    state["current"] = None
    progress.save("ITERATION_BROWSER_ASSESSED", iteration_browser=deepcopy(state))
    return page
