import hashlib
import os
import re
import stat
from datetime import UTC, datetime, timedelta

from flask import current_app

from app.download_proof_contract import validate_download_structure
from app.mock_browser_files import browser_directories
from app.pipeline_check_collection import collect_check, require_no_findings


def read_download_proof(current, width, proof, checked_at, *, sequence_limit=256, return_content=False):
    sequence = r"([0-9]{3})" if sequence_limit is not None else r"([0-9]{3,9})"
    pattern = re.escape(current["id"]) + "-" + str(width) + r"-download-" + sequence + r"\.bin"
    match = re.fullmatch(pattern, proof["file"])
    if not match or sequence_limit is not None and int(match[1]) >= sequence_limit:
        raise ValueError("Download-Datei gehört nicht zum eigenen Browserauftrag und zur angeforderten Ansicht")
    path = browser_directories()[1] / proof["file"]
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(attributes.st_mode)
            or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"]
            or stat.S_IMODE(attributes.st_mode) != 0o640
        ):
            raise ValueError("Downloadnachweis benötigt eine geschützte eigene Browserdatei")
        if attributes.st_size != proof["bytes"] or not 0 < attributes.st_size <= 20 * 1024 * 1024:
            raise ValueError("Downloadnachweis besitzt keine passende begrenzte Dateigröße")
        issued = datetime.fromisoformat(current["expires_at"]) - timedelta(minutes=15)
        modified = datetime.fromtimestamp(attributes.st_mtime, UTC)
        if not issued - timedelta(seconds=1) <= modified <= checked_at + timedelta(seconds=1):
            raise ValueError("Downloadnachweis gehört nicht zur Laufzeit des Browserauftrags")
        if hashlib.file_digest(source, "sha256").hexdigest() != proof["sha256"]:
            raise ValueError("Tatsächlich heruntergeladene Datei wurde nachträglich verändert")
        if return_content:
            source.seek(0)
            content = source.read(20 * 1024 * 1024 + 1)
            if len(content) != proof["bytes"] or hashlib.sha256(content).hexdigest() != proof["sha256"]:
                raise ValueError("Tatsächlich heruntergeladene Datei wurde während des Lesens verändert")
            return content


def attest_download_results(proof, current, contracts, checked_at):
    expected = {contract["id"]: contract for contract in contracts}
    used, total, findings = set(), 0, []
    for view in proof["views"]:
        for download in view.get("downloads", []):

            def attest_download(download=download, view=view):
                nonlocal total
                validate_download_structure(download, expected[download["id"]])
                if download["file"] in used:
                    raise ValueError("Eine Download-Datei darf nicht für mehrere Browseraktionen wiederverwendet werden")
                used.add(download["file"])
                total += download["bytes"]
                if len(used) > 256 or total > 256 * 1024 * 1024:
                    raise ValueError("Downloadnachweise überschreiten die begrenzte Auftragsgröße")
                read_download_proof(current, view["width"], download, checked_at)
                download["comparison"] = {"policy": 1, "status": "PASSED"}

            collect_check("download", str(download.get("id", "Website")), attest_download, findings)
    require_no_findings("downloads", findings)
