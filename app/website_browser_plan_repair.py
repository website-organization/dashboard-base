from copy import deepcopy

from app.agent_errors import CodexTimeout
from app.inspection_prerequisites import InspectionNotCheckable
from app.website_inspection_trace import assess_inspection


def assess_browser_plan(prompt, schema, validate):
    original = deepcopy(prompt)
    for attempt in range(3):
        try:
            response = assess_inspection(prompt, schema, document_input=True)
        except CodexTimeout:
            if attempt == 2:
                raise
            continue
        try:
            return validate(deepcopy(response))
        except InspectionNotCheckable:
            raise
        except ValueError as error:
            if attempt == 2:
                raise
            prompt = {
                **original,
                "previous_plan": response,
                "validation_error": str(error),
                "repair_instructions": (
                    "Korrigiere den ungültigen Prüfplan anhand des konkreten Validierungsfehlers und betroffenen Prüffalls. "
                    "Erhalte die ausgewählte Stichprobe, ihre Kennungen und fachlichen Erwartungen. "
                    "Normale Aktionen benötigen einen geprüften Ausgangszustand und eine anschließende Ergebnisprüfung. "
                    "download und form prüfen ihr Ergebnis selbst und dürfen nach einer Ausgangsprüfung den Fall abschließen. "
                    "download prüft Dateiinhalt und Dateinamen; form prüft die signierte Serverbestätigung. "
                    "Liefere den vollständigen korrigierten Plan im unveränderten Antwortschema. "
                    "Prüfe noch keine Websitefehler und ändere keine Website-Dateien. Der Plan ist noch nicht veröffentlicht."
                ),
            }
