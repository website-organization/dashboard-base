from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

from app.source_function_inventory import inventory_digest
from app.source_page_progress import SourcePageCoordinator, SourcePageProgress
from app.test_cases.source_fixtures import source_page
from integration.support import IntegrationCase


class SourceCaptureCheckpointCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.initial = {"pipeline": {"round": 1}, "token": "own-capture"}
        self.parent = SimpleNamespace(build_id=1, payload={}, brief={"source_url": "https://own.example.invalid/"}, state=deepcopy(self.initial))
        self.writes = []
        self.parent.verify = lambda lock=False: None

        def save(stage, **values):
            self.writes.append(deepcopy(values))
            self.parent.state.update(values, stage=stage)

        self.parent.save = save
        self.enterContext(patch("app.source_page_goal.page_capture_directory", return_value=self.directory))
        self.coordinator = SourcePageCoordinator(self.parent)
        self.keys = [self.coordinator.add(f"https://own.example.invalid/page-{index}") for index in range(2)]

    def source(self, index):
        page = source_page(f"<p>Own source {index}</p>", f"https://own.example.invalid/page-{index}")
        page["scripts"] = [{"url": "https://own.example.invalid/shared.js", "text": "own-large-original-script" * 4000}]
        return {"source_url": page["url"], "pages": [page], "capture_pending": []}

    def test_child_checkpoints_survive_without_global_save_and_do_not_repack_original_scripts(self):
        self.coordinator.flush(force=True)
        for index, key in enumerate(self.keys):
            source = self.source(index)
            child = SourcePageProgress(self.coordinator, key)
            child.save("SOURCE_CAPTURE", source=source, original_snapshot={"source_sha256": inventory_digest(source)})
            for step in range(8):
                child.save("SOURCE_RESOURCES", own_progress=step)
        self.assertEqual(len(self.writes), 1)
        recovered_parent = SimpleNamespace(**{**vars(self.parent), "state": deepcopy(self.initial)})
        recovered = SourcePageCoordinator(recovered_parent)
        self.assertEqual(set(recovered.goals), set(self.keys))
        self.assertTrue(all(goal["state"]["own_progress"] == 7 for goal in recovered.goals.values()))
        self.coordinator.flush(force=True)
        self.assertEqual(len(self.writes), 2)
        self.assertNotIn("own-large-original-script", str(self.writes[-1]))
        self.assertTrue(all("state" not in goal for goal in self.writes[-1]["source_page_goals"].values()))
        self.assertEqual(self.writes[-1]["source"]["pages"][0]["_capture_counts"]["text"], 1)

    def test_slow_page_file_write_does_not_hold_the_shared_coordinator_lock(self):
        blocked, release = Event(), Event()
        persist = self.coordinator.checkpoints.persist

        def writing(record):
            if record.get("state", {}).get("marker") == "slow":
                blocked.set()
                self.assertTrue(release.wait(10))
            return persist(record)

        def save(index, marker):
            with self.application.app_context():
                SourcePageProgress(self.coordinator, self.keys[index]).save("SOURCE_RESOURCES", marker=marker)

        with patch.object(self.coordinator.checkpoints, "persist", side_effect=writing), ThreadPoolExecutor(max_workers=2) as executor:
            slow = executor.submit(save, 0, "slow")
            self.assertTrue(blocked.wait(3))
            try:
                executor.submit(save, 1, "fast").result(timeout=3)
                self.assertFalse(slow.done())
            finally:
                release.set()
            slow.result(timeout=3)

    def test_retry_generation_does_not_restore_previous_capture_heads(self):
        SourcePageProgress(self.coordinator, self.keys[0]).save("SOURCE_RESOURCES", marker="previous capture")
        self.parent.state["pipeline"]["rounds"] = [{"phases": {"0": {"retry_generation": 1}}}]
        self.assertFalse(SourcePageCoordinator(self.parent).goals)
