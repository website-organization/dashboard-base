import json
import os
import sys
from pathlib import Path

from app.runner_commands import run_command
from integration.process_fixtures import NativeProcessCase


class ActualMeasurementProcessCases(NativeProcessCase):
    def test_actual_measurement_fifo_is_rejected_without_waiting_for_a_writer(self):
        metrics = self.directory / "hosting-metrics"
        metrics.mkdir(mode=0o700)
        os.mkfifo(metrics / "status.json", mode=0o600)
        program = (
            "import json,os,sys\n"
            "from pathlib import Path\n"
            "from types import SimpleNamespace\n"
            f"sys.path.insert(0,{str(Path.cwd())!r})\n"
            "from flask import Flask\n"
            "from app.hosting_measurement import read_measurement\n"
            "application=Flask(__name__)\n"
            f"application.config.update(WEBSITE_PRODUCTION_STORAGE_DIRECTORY={str(self.directory / 'production-websites')!r},"
            "WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())\n"
            "with application.app_context():\n"
            " try:read_measurement(SimpleNamespace(id='server1',ipv4='213.165.93.96',role='PRODUCTION'))\n"
            " except ValueError:print(json.dumps({'status':'REJECTED_NONREGULAR_MEASUREMENT'}))\n"
            " else:raise AssertionError('FIFO must not be accepted')\n"
        )
        result = run_command([sys.executable, "-c", program], self.directory, self.environment, timeout=5)
        self.assertEqual(json.loads(result), {"status": "REJECTED_NONREGULAR_MEASUREMENT"})
