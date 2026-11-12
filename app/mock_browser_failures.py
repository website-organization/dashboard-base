import re

from app.build_progress import check_job_lease
from app.database import database

proof_failures = {
    "Vollständiger Browsernachweis fehlt": "BROWSER_PROOF_FIELDS_INVALID",
    "Browsernachweis gehört zu einem anderen Testschritt": "BROWSER_PROOF_IDENTITY_INVALID",
    "Zeitpunkt des Browsernachweises ist ungültig": "BROWSER_PROOF_TIME_INVALID",
    "Ungültiges Browserergebnis": "BROWSER_PROOF_STATUS_INVALID",
    "Browserprüfpunkte fehlen": "BROWSER_PROOF_CHECKS_MISSING",
    "Browsernachweis enthält fremde Prüfpunkte": "BROWSER_PROOF_CHECKS_INVALID",
    "Browserprüfung ist nicht vollständig bestanden": "BROWSER_PROOF_INCOMPLETE",
    "Browser-Screenshots fehlen oder sind zu umfangreich": "BROWSER_PROOF_IMAGE_COUNT_INVALID",
    "Screenshot-Nachweis ist ungültig": "BROWSER_PROOF_IMAGE_FIELDS_INVALID",
    "Screenshot-Kennung ist ungültig": "BROWSER_PROOF_IMAGE_NAME_INVALID",
    "Screenshot enthält kein begrenztes JPEG": "BROWSER_PROOF_IMAGE_INVALID",
    "Browsernachweis enthält nicht alle erwarteten Ansichten": "BROWSER_PROOF_IMAGES_INCOMPLETE",
    "Begrenzte Softwareversionsliste erforderlich": "BROWSER_PROOF_VERSIONS_INVALID",
    "Vollständiger Softwareversionsnachweis erforderlich": "BROWSER_PROOF_VERSIONS_INVALID",
    "Ungültige Browser-Softwareversion": "BROWSER_PROOF_VERSIONS_INVALID",
    "Doppelte Browser-Softwareversion": "BROWSER_PROOF_VERSIONS_INVALID",
}


class BrowserStepFailure(ValueError):
    def __init__(self, code):
        self.code = code if isinstance(code, str) and re.fullmatch(r"[A-Z_]{1,80}", code) else "BROWSER_STEP_FAILED"
        super().__init__(self.code)


def proof_failure_code(error):
    return proof_failures.get(str(error), "BROWSER_PROOF_INVALID")


def reject_browser_task(task, code):
    failure = BrowserStepFailure(code)
    task.status, task.proof = "FAILED", {"error": failure.code}
    check_job_lease(lock=True)
    database.session.commit()
    raise failure
