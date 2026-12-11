from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Event, RLock, Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.goal_tool_dispatcher import GoalToolDispatcher
from app.website_goal_validation import validate_goal
from integration.support import IntegrationCase


class GoalValidationRecoveryCases(TestCase):
    def test_snapshot_releases_mutation_lock_and_rejects_changed_dependencies(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            site = root / "site"
            (site / "src").mkdir(parents=True)
            (site / "src/main.tsx").write_text('import value from "./shared"; export default value;')
            (site / "src/shared.ts").write_text("export default 1;")
            access = SimpleNamespace(
                workspace=SimpleNamespace(site=site, root=root),
                entry="src/main.tsx",
                mutation_lock=RLock(),
                page={"path": "index.html"},
                digest=lambda name: "own",
                validation=None,
            )
            entered, release, acquired = Event(), Event(), Event()
            failures = []

            def command(arguments, snapshot, environment, timeout):
                self.assertNotEqual(snapshot, site)
                self.assertEqual((snapshot / "src/shared.ts").read_text(), "export default 1;")
                entered.set()
                self.assertTrue(release.wait(5))
                return "Own check passed"

            def validate():
                try:
                    validate_goal(access)
                except ValueError as error:
                    failures.append(str(error))

            def change():
                with access.mutation_lock:
                    (site / "src/shared.ts").write_text("export default 2;")
                    acquired.set()

            with patch("app.website_goal_validation.run_command", side_effect=command):
                validation = Thread(target=validate)
                validation.start()
                self.assertTrue(entered.wait(5))
                writer = Thread(target=change)
                writer.start()
                self.assertTrue(acquired.wait(2))
                release.set()
                writer.join(5)
                validation.join(5)
            self.assertEqual(len(failures), 1)
            self.assertIn("verändert", failures[0])
            self.assertIsNone(access.validation)
            with patch("app.website_goal_validation.run_command", return_value="Own check passed"):
                self.assertEqual(validate_goal(access)["status"], "PASSED")


class GoalDispatcherRecoveryCases(IntegrationCase):
    def test_independent_tools_reply_while_another_call_waits_and_keep_their_ids(self):
        blocked, release, fast = Event(), Event(), Event()
        replies = []
        server = SimpleNamespace(events={"own": Queue()})

        def reply(message):
            if message["id"] == "slow":
                blocked.set()
                release.wait(5)
            else:
                fast.set()
            replies.append((message["id"], message["params"]["turnId"]))

        with self.application.app_context():
            dispatcher = GoalToolDispatcher(server, "own", reply)
            try:
                dispatcher.submit({"id": "slow", "params": {"turnId": "first", "tool": "read_website_file"}})
                self.assertTrue(blocked.wait(5))
                dispatcher.submit({"id": "fast", "params": {"turnId": "second", "tool": "read_website_file"}})
                self.assertTrue(fast.wait(2))
                self.assertNotIn(("slow", "first"), replies)
                release.set()
            finally:
                release.set()
                dispatcher.close()
            self.assertCountEqual(replies, [("fast", "second"), ("slow", "first")])
            dispatcher.submit({"id": "fast", "params": {"turnId": "second", "tool": "read_website_file"}})
            self.assertEqual(len(replies), 2)
