import hashlib
import os
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from flask import Flask
from PIL import Image

from app.panorama_snapshot import read_panorama_snapshot


class PanoramaSnapshotCases(TestCase):
    def test_snapshot_is_bound_to_its_own_job_view_content_worker_owner_and_execution_time(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            requests, responses = root / "requests", root / "responses"
            requests.mkdir(mode=0o700)
            responses.mkdir(mode=0o700)
            application = Flask(__name__)
            application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
            output = BytesIO()
            Image.new("RGB", (100, 80), "red").save(output, format="JPEG")
            content = output.getvalue()
            identifier = "a" * 32
            current = {"id": identifier, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
            path = responses / (identifier + "-1440-000.jpg")
            path.write_bytes(content)
            path.chmod(0o640)
            checked = datetime.now(UTC)
            image = {"file": path.name, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
            with application.app_context():
                self.assertEqual(read_panorama_snapshot(current, 1440, image, checked).size, (100, 80))
                for change in ["foreign", "view", "hash", "size", "loose", "owner", "old"]:
                    selected = dict(image)
                    width = 1440
                    if change == "foreign":
                        selected["file"] = "b" * 32 + "-1440-000.jpg"
                    elif change == "view":
                        width = 390
                    elif change == "hash":
                        selected["sha256"] = "f" * 64
                    elif change == "size":
                        selected["bytes"] += 1
                    elif change == "loose":
                        path.chmod(0o644)
                    elif change == "owner":
                        application.config["MOCK_BROWSER_UID"] += 1
                    else:
                        moment = (datetime.now(UTC) - timedelta(hours=1)).timestamp()
                        os.utime(path, (moment, moment))
                    with self.subTest(change=change), self.assertRaises(ValueError):
                        read_panorama_snapshot(current, width, selected, checked)
                    path.chmod(0o640)
                    application.config["MOCK_BROWSER_UID"] = os.geteuid()
                    moment = checked.timestamp()
                    os.utime(path, (moment, moment))
                path.unlink()
                outside = root / "unrelated"
                outside.write_bytes(b"own untouched marker")
                path.symlink_to(outside)
                with self.assertRaises(OSError):
                    read_panorama_snapshot(current, 1440, image, checked)
                self.assertEqual(outside.read_bytes(), b"own untouched marker")
                path.unlink()
                os.mkfifo(path, mode=0o640)
                with self.assertRaises(ValueError):
                    read_panorama_snapshot(current, 1440, image, checked)
