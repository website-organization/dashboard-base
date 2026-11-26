from app.media_process import MediaUnavailable
from app.website_validation import SiteValidationError


class ImageInformationConflict(MediaUnavailable):
    def __init__(self, assets, readings, confirmed):
        super().__init__("Unabhängige Original-Bildlesungen widersprechen sich oder enthalten noch unlesbare Informationen")
        self.assets = {asset.source_sha256: asset.source_url for asset in assets}
        self.readings = {digest: [reading[digest] for reading in readings] for digest in self.assets}
        self.confirmed = confirmed


def information_correction(progress, error):
    findings = dict(progress.state.get("source_information_findings", {}))
    issues = []
    for digest, url in error.assets.items():
        evidence = {"source_sha256": digest, "url": url, "readings": error.readings[digest]}
        findings[digest] = evidence
        issues.append(
            {
                "path": url,
                "code": "original-image-information-conflict",
                "message": "Bildinformationen erneut anhand der Originalpixel prüfen; offene Lesungen sind als Nachweis gespeichert.",
                "evidence": evidence,
            }
        )
    progress.save("SOURCE_IMAGE_INFO", source_information_findings=findings)
    return SiteValidationError({"step": "original_information", "issues": issues})


def clear_information_findings(progress, confirmed):
    previous = progress.state.get("source_information_findings", {})
    remaining = {digest: value for digest, value in previous.items() if digest not in confirmed}
    if remaining == previous:
        return
    values = {"source_information_findings": remaining}
    if not remaining and (progress.state.get("feedback") or {}).get("step") == "original_information":
        values.update(feedback=None, validation_error=None)
    progress.save(progress.state.get("stage", "SOURCE_IMAGE_INFO"), **values)
