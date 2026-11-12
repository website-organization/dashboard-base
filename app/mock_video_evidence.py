def video_evidence_required(report):
    if not isinstance(report, dict):
        raise ValueError("Website-Testbericht benötigt eine eindeutige Nachweisfassung")
    if "video_evidence_version" not in report:
        return False
    version = report["video_evidence_version"]
    if type(version) is not int or version != 1:
        raise ValueError("Unbekannte Video-Nachweisfassung")
    return True
