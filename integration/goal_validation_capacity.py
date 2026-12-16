from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Event, RLock, Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.job_project_implementation import goal_tool_details
from app.website_goal_validation import validate_goal


class GoalValidationCapacityCases(TestCase):
    def test_direct_and_tool_validations_share_capacity_before_copying(self):
        entered, second, release, waiting = Event(), Event(), Event(), Event()
        failures = []
        observations = []
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            site = root / "site"
            site.mkdir()
            (site / "entry.ts").write_text("export default 1;")
            access = SimpleNamespace(
                workspace=SimpleNamespace(site=site, root=root),
                entry="entry.ts",
                mutation_lock=RLock(),
                page={"path": "index.html"},
                digest=lambda name: "own",
                validation=None,
                validation_observer=lambda value: observations.append(value["validation_check"]),
            )

            def command(*arguments):
                if entered.is_set():
                    second.set()
                else:
                    entered.set()
                    if not release.wait(5):
                        raise RuntimeError("Validation test did not release its first compiler")
                return "PASSED"

            def validate():
                try:
                    validate_goal(access)
                except BaseException as error:
                    failures.append(error)

            with (
                patch("app.validation_capacity.validation_slots", BoundedSemaphore(1)),
                patch("app.validation_capacity.check_process_job", side_effect=lambda **keywords: waiting.set()),
                patch("app.website_goal_validation.run_command", side_effect=command),
            ):
                first = Thread(target=validate)
                other = Thread(target=validate)
                try:
                    first.start()
                    self.assertTrue(entered.wait(2))
                    waiting.clear()
                    other.start()
                    self.assertTrue(waiting.wait(2))
                    self.assertFalse(second.is_set())
                    self.assertEqual(len(list(root.glob("goal-validation-*"))), 1)
                finally:
                    release.set()
                    first.join(5)
                    other.join(5)
                self.assertTrue(second.is_set())
                self.assertFalse(failures)
                self.assertEqual([row["status"] for row in observations].count("WAITING"), 2)
                self.assertEqual([row["status"] for row in observations].count("RUNNING"), 2)
                self.assertEqual([row["status"] for row in observations].count("PASSED"), 2)
                details = goal_tool_details({"validation_check": observations[-1]})
                self.assertEqual(details[0], {"label": "Seitenvalidierung", "value": "PASSED"})
                self.assertTrue(any(row["label"] == "Prüfwarteschlange" for row in details))
