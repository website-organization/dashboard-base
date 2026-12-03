from pathlib import PurePosixPath

from app.agent_generation import requested_changes
from app.website_source_formatting import managed_source_paths


def correct_model_candidate(progress, repository, workspace, findings):
    feedback = {"step": "technical_cleanup", "issues": [{"path": "Website", "code": "technical-errors", "details": findings}]}
    brief = {
        **progress.brief,
        "current_website": progress.state.get("update_source", progress.state.get("source")),
        "update_plan": progress.state.get("update_plan"),
        "validation_feedback": feedback,
        "task": "Behebe ausschließlich die konkret gemeldeten Lint-, TypeScript-, Format- und Dateigrenzenfehler. "
        "Erhalte Design, Seitenzuordnung, Inhalte, Medien und Besucherfunktionen. Ändere keine Konfigurationen, Prüfregeln "
        "oder vorbereiteten geschützten Module. Unterdrücke keine Regeln oder Fehler. Liefere nur die notwendigen Codeänderungen. "
        "Die Dateigrenzen müssen nach der verbindlichen Formatierung eingehalten werden; teile große Dateien in lokale Module auf.",
    }
    response = requested_changes(progress, workspace, brief, None)
    names = {entry["path"] for entry in response["files"]} | set(response["delete"])
    protected = managed_source_paths(progress.state)
    allowed = {".html", ".css", ".ts", ".tsx", ".json", ".svg", ".txt"}
    if response.get("media") or names.intersection(protected) or any(PurePosixPath(name).suffix not in allowed for name in names):
        raise ValueError("Technische Korrektur darf keine Medien oder vorbereiteten geschützten Module verändern")
    if any(PurePosixPath(name).suffix == ".html" for name in response["delete"]):
        raise ValueError("Technische Korrektur darf keine Seiten entfernen")
    before = workspace.inventory()
    if any(PurePosixPath(name).suffix == ".html" and name not in before for name in names):
        raise ValueError("Technische Korrektur darf keine zusätzlichen Seiten anlegen")
    workspace.apply({"files": response["files"], "delete": response["delete"]})
    return {"method": "MODEL"}
