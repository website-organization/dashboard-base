import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from flask import Flask

from app.download_received import attest_download_results, read_download_proof
from app.test_cases.function_download_fixtures import original_download_fixture, original_download_results


class DownloadReceivedCases(TestCase):
    def test_download_receipt_checks_real_worker_files_hashes_permissions_time_job_and_view_before_attestation(self):
        _, inventory, plan, contract, content = original_download_fixture()
        current = {"id": "a" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
        proof = original_download_results(inventory, plan, contract, current["id"])
        with TemporaryDirectory() as location:
            root = Path(location)
            requests, responses = root / "requests", root / "responses"
            requests.mkdir(mode=0o700)
            responses.mkdir(mode=0o700)
            application = Flask(__name__)
            application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
            for view in proof["views"]:
                path = responses / view["downloads"][0]["file"]
                path.write_bytes(content)
                path.chmod(0o640)
            checked = datetime.now(UTC)
            download = proof["views"][0]["downloads"][0]
            path = responses / download["file"]
            with application.app_context():
                for change in ["hash", "size", "loose", "owner", "old", "foreign", "view"]:
                    selected, width = dict(download), 1440
                    if change == "hash":
                        path.write_bytes(b"x" * len(content))
                    elif change == "size":
                        selected["bytes"] += 1
                    elif change == "loose":
                        path.chmod(0o644)
                    elif change == "owner":
                        application.config["MOCK_BROWSER_UID"] += 1
                    elif change == "old":
                        moment = (checked - timedelta(hours=1)).timestamp()
                        os.utime(path, (moment, moment))
                    elif change == "foreign":
                        selected["file"] = "b" * 32 + "-1440-download-000.bin"
                    else:
                        width = 390
                    with self.subTest(change=change), self.assertRaises(ValueError):
                        read_download_proof(current, width, selected, checked)
                    path.write_bytes(content)
                    path.chmod(0o640)
                    os.utime(path, (checked.timestamp(), checked.timestamp()))
                    application.config["MOCK_BROWSER_UID"] = os.geteuid()
                path.unlink()
                outside = root / "unrelated"
                outside.write_bytes(content)
                path.symlink_to(outside)
                with self.assertRaises(OSError):
                    read_download_proof(current, 1440, download, checked)
                path.unlink()
                path.write_bytes(content)
                path.chmod(0o640)
                attest_download_results(proof, current, [contract], datetime.now(UTC))
                self.assertTrue(all(view["downloads"][0]["comparison"] == {"policy": 1, "status": "PASSED"} for view in proof["views"]))
