import re
from pathlib import PurePosixPath

from app.agent_errors import CodexExecutionError


def missing_page_tool_response(access, answer):
    if getattr(access, "code_only", False) or not hasattr(access, "entry"):
        return False
    if not re.search(r"\b(?:TOOL_RESPONSE_MISSING|keine Werkzeugantwort(?:en)?|no tool response)\b", answer or "", re.IGNORECASE):
        return False
    directory = PurePosixPath(access.entry).parent
    return any(PurePosixPath(path).is_relative_to(directory) and (access.workspace.site / path).is_file() for path in access.written)


def recheck_page(access, observe):
    try:
        result = access.call("validate_implementation", {})
    except (ValueError, OSError, CodexExecutionError) as error:
        result = {"status": "FAILED", "error": str(error)}
        instruction = "Die Nachprüfung der gespeicherten Seite ist fehlgeschlagen. Behebe den konkreten Fehler und validiere erneut: " + str(error)
    else:
        instruction = "Der Runner hat die gespeicherte Seite erfolgreich validiert. Prüfe die Vollständigkeit und schließe das erfüllte Goal ab."
    observe({"runner_validation": result, "validation": result, "files": sorted(access.written)})
    return instruction
