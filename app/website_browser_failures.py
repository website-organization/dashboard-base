import json
from uuid import uuid4

from app.website_browser_execution_errors import browser_case_execution_problem


def layout_finding(view, page_id, path):
    presentation = view["presentation"] or {}
    width = view["width"]
    if "layout_width" in presentation:
        evidence = f"Gerät {width} × 1000 px, gemessenes Layout {presentation['layout_width']} × {presentation['viewport_height']} px"
    elif "INSPECTION_LAYOUT_FAILED" in view["errors"]:
        evidence = f"Playwright hat bei {width} px horizontalen Überlauf oder abgeschnittenen Text festgestellt"
    else:
        return None
    return {
        "id": uuid4().hex,
        "status": "OPEN",
        "path": path,
        "problem": "Seitenlayout passt nicht vollständig in die vorgesehene Ansicht",
        "evidence": evidence,
        "expected": "Inhalte passen in den Viewport und sind vollständig lesbar",
        "element_ids": [f"{page_id}:layout:{width}"],
    }


def browser_page_failures(page, page_id):
    findings, execution = [], []
    affected = set()
    evidence = []
    for view in page["proof"]["views"]:
        expected = [case for case in page["program"]["cases"] if view["width"] in case["widths"]]
        details = {key: view.get(key, []) for key in ("width", "errors", "diagnostics")}
        details["cases"] = [entry["result"] for entry in view["cases"]]
        evidence.append(details)
        if not page.get("change_only") and (layout := layout_finding(view, page_id, page["path"])):
            findings.append(layout)
        recorded = {entry["result"]["id"] for entry in view["cases"]}
        missing = [case for case in expected if case["id"] not in recorded]
        infrastructure = [
            code
            for code in view["errors"]
            if code.startswith(("FUNCTION_PRESENTATION_", "INSPECTION_TASK_"))
            or code in {"INSPECTION_STATE_CAPTURE_FAILED", "INSPECTION_VIEW_FAILED", "INSPECTION_REQUEST_BLOCKED", "INSPECTION_REDIRECT_BLOCKED"}
        ]
        if not view["presentation"]:
            execution.append(
                {
                    "status": "NOT_CHECKED",
                    "path": page["path"],
                    "width": view["width"],
                    "problem": "Übersichtsaufnahme nicht auswertbar",
                    "evidence": json.dumps(details, ensure_ascii=False),
                    "element_ids": [],
                }
            )
        if missing or infrastructure:
            execution.append(
                {
                    "status": "NOT_CHECKED",
                    "path": page["path"],
                    "width": view["width"],
                    "problem": "Prüfablauf unvollständig oder durch Prüfzugriff eingeschränkt",
                    "evidence": json.dumps(details, ensure_ascii=False),
                    "element_ids": [page_id + ":" + case["id"] for case in (missing or expected)],
                }
            )
        untested = set()
        for entry in view["cases"]:
            result = entry["result"]
            problem = browser_case_execution_problem(view, result)
            if result["status"] != "PASSED" and problem:
                untested.add(result["id"])
                execution.append(
                    {
                        "status": "NOT_CHECKED",
                        "path": page["path"],
                        "width": view["width"],
                        "problem": problem,
                        "evidence": json.dumps(details, ensure_ascii=False),
                        "element_ids": [page_id + ":" + result["id"]],
                    }
                )
        failed = {entry["result"]["id"] for entry in view["cases"] if entry["result"]["status"] != "PASSED"} - untested
        handled = {*infrastructure, "INSPECTION_LAYOUT_FAILED", "INSPECTION_OVERVIEW_FAILED"}
        errors = [code for code in view["errors"] if code not in handled]
        if infrastructure and not any(entry.get("status", 0) >= 400 for entry in view.get("diagnostics", [])):
            errors = [code for code in errors if code not in {"INSPECTION_RESOURCE_FAILED", "INSPECTION_SCRIPT_ERROR"}]
        if untested:
            untested_urls = set()
            for diagnostic in view.get("diagnostics", []):
                if diagnostic.get("code", "").startswith("FUNCTION_DOWNLOAD_"):
                    try:
                        if json.loads(diagnostic["message"]).get("case_id") in untested:
                            untested_urls.add(diagnostic["url"])
                    except (ValueError, TypeError):
                        pass
            resource_errors = [
                entry
                for entry in view.get("diagnostics", [])
                if entry.get("code") == "INSPECTION_RESOURCE_FAILED" and entry.get("url") not in untested_urls
            ]
            if not resource_errors:
                errors = [code for code in errors if code != "INSPECTION_RESOURCE_FAILED"]
        if errors and not failed:
            failed = recorded - untested
        affected.update(page_id + ":" + identifier for identifier in failed)
    recorded_widths = {view["width"] for view in page["proof"]["views"]}
    for width in sorted({1440, 390} - recorded_widths):
        execution.append(
            {
                "status": "NOT_CHECKED",
                "path": page["path"],
                "width": width,
                "problem": "Browserprüfung lieferte für diese Ansichtsbreite keinen Nachweis",
                "evidence": page["proof"]["error"] or "Browserbelege fehlen",
                "element_ids": [page_id + ":" + case["id"] for case in page["program"]["cases"] if width in case["widths"]],
            }
        )
    if affected:
        findings.append(
            {
                "id": uuid4().hex,
                "status": "OPEN",
                "path": page["path"],
                "problem": "Playwright-Prüfung mit aktuellen Abweichungen",
                "evidence": json.dumps(evidence, ensure_ascii=False),
                "expected": "Ausgewählte Funktionen und Inhalte funktionieren auf der tatsächlichen Vorschau",
                "element_ids": sorted(affected),
            }
        )
    return findings, execution
