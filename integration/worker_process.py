import os
import signal
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.serve import serve
from app.worker_process import run_worker_process


class WorkerProcessCases(TestCase):
    def test_supervisor_runs_exactly_one_optional_worker_and_stops_other_services_when_it_exits(self):
        for enabled in ("true", "false"):
            children = []

            def spawn(command, children=children, **keywords):
                child = Mock(pid=1000 + len(children), returncode=0)
                child.command = command
                child.poll.side_effect = lambda: 0 if child is children[-1] else None
                children.append(child)
                return child

            with (
                self.subTest(enabled=enabled),
                patch.dict(os.environ, {"WORKER_ENABLED": enabled, "WEBSITE_LOCAL_PREVIEW": "false"}),
                patch("app.serve.local_browser_runtime", return_value=None),
                patch("app.serve.signal.signal"),
                patch("app.serve.subprocess.Popen", side_effect=spawn),
                patch("app.serve.os.killpg") as kill,
            ):
                self.assertEqual(serve(), 1)
            workers = [child for child in children if child.command[-1] == "app.worker_process"]
            self.assertEqual(len(workers), int(enabled == "true"))
            self.assertEqual({call.args for call in kill.call_args_list}, {(child.pid, signal.SIGTERM) for child in children[:-1]})
            self.assertTrue(all(child.wait.called for child in children))

    def test_lost_worker_thread_terminates_process_instead_of_silently_disabling_jobs(self):
        application = SimpleNamespace()
        thread = Mock()
        thread.is_alive.side_effect = [True, False]
        with (
            patch("app.worker_process.create_app", return_value=application),
            patch("app.worker_process.start_worker", return_value=thread) as start,
            self.assertRaisesRegex(RuntimeError, "unerwartet"),
        ):
            run_worker_process()
        start.assert_called_once_with(application)
        thread.join.assert_called_once_with(timeout=1)
