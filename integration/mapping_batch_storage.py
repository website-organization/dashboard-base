import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app import create_app
from app.website_mapping_checkpoints import mapping_checkpoint_data
from app.website_mapping_parallel import assign_mapping_batches


class MappingBatchStorageCases(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        application = create_app()
        context = application.app_context()
        context.push()
        self.addCleanup(context.pop)
        root = patch("app.website_mapping_checkpoints.build_artifact_directory", return_value=self.root)
        root.start()
        self.addCleanup(root.stop)
        self.stage = {
            "round": 1,
            "input_sha256": "a" * 64,
            "catalogue_sha256": "b" * 64,
            "assignment_policy": 3,
            "batch_size": 8,
            "status": "RUNNING",
            "data": {"elements": {}, "functions": [], "corrections": []},
        }
        self.progress = SimpleNamespace(build_id=1, state={"pipeline": {"round": 1, "policy": 6}, "website_planning": {"MAPPING": self.stage}})
        self.progress.verify = lambda: None
        self.saves = []

        def save(stage, **values):
            self.progress.state.update(values)
            self.saves.append(deepcopy(self.progress.state["website_planning"]["MAPPING"]))

        self.progress.save = save
        self.catalogue = {"items": [{"id": f"item-{index}"} for index in range(18)]}
        self.calls = []

    def assign(self, progress, context, batch):
        self.calls.append([item["id"] for item in batch])
        return {"elements": deepcopy(batch), "corrections": [{"finding_id": batch[0]["id"]}], "findings": []}

    def run_batches(self, assign=None):
        return assign_mapping_batches(
            self.progress, self.progress.state["website_planning"]["MAPPING"], {"functions": []}, self.catalogue, assign or self.assign
        )

    def test_only_new_packets_are_written_and_resume_and_explicit_reads_restore_all_results(self):
        stage, known = self.run_batches()
        saved = deepcopy(self.progress.state["website_planning"]["MAPPING"])
        self.assertEqual(len(known), 18)
        self.assertEqual(len(self.calls), 3)
        self.assertTrue(all(not snapshot["data"]["elements"] for snapshot in self.saves))
        references = saved["batch_results"]
        self.assertEqual(len(references), 3)
        for reference in references.values():
            self.assertLessEqual(len(json.loads((self.root / reference["file"]).read_text())["result"]["elements"]), 8)
        timestamps = {key: (self.root / reference["file"]).stat().st_mtime_ns for key, reference in references.items()}
        restored = mapping_checkpoint_data(1, saved, 6)
        self.assertEqual(restored["elements"], known)
        self.assertEqual(restored["corrections"], stage["data"]["corrections"])
        self.calls.clear()
        restarted, repeated = self.run_batches()
        self.assertEqual(self.calls, [])
        self.assertEqual(repeated, known)
        self.assertEqual(restarted["data"]["corrections"], restored["corrections"])
        self.assertEqual(timestamps, {key: (self.root / reference["file"]).stat().st_mtime_ns for key, reference in references.items()})

    def test_failed_packet_retries_without_repeating_successful_packets(self):
        def fail_one(progress, context, batch):
            if batch[0]["id"] == "item-8":
                raise ValueError("Ein Paket fehlgeschlagen")
            return self.assign(progress, context, batch)

        with self.assertRaisesRegex(ValueError, "Ein Paket fehlgeschlagen"):
            self.run_batches(fail_one)
        saved = self.progress.state["website_planning"]["MAPPING"]
        self.assertEqual(len(saved["batch_results"]), 2)
        self.assertEqual(len(saved["batch_failures"]), 1)
        self.assertEqual(len(mapping_checkpoint_data(1, saved, 6)["elements"]), 10)
        self.calls.clear()
        _, known = self.run_batches()
        self.assertEqual(self.calls, [[f"item-{index}" for index in range(8, 16)]])
        self.assertEqual(len(known), 18)
        self.assertEqual(self.progress.state["website_planning"]["MAPPING"]["batch_failures"], {})

    def test_existing_accumulated_results_are_migrated_without_repeating_completed_work(self):
        originals = self.catalogue["items"][:8]
        self.stage["data"]["elements"] = {item["id"]: item for item in originals}
        self.stage["completed_batches"] = ["elements:0"]
        _, known = self.run_batches()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(len(known), 18)
        self.assertFalse(self.progress.state["website_planning"]["MAPPING"]["data"]["elements"])
        self.assertEqual(len(self.progress.state["website_planning"]["MAPPING"]["batch_results"]), 3)

    def test_modified_packets_and_references_to_other_planning_inputs_are_rejected(self):
        self.run_batches()
        saved = deepcopy(self.progress.state["website_planning"]["MAPPING"])
        other = {**saved, "input_sha256": "c" * 64}
        with self.assertRaisesRegex(ValueError, "aktuellen Planungsstand"):
            mapping_checkpoint_data(1, other, 6)
        reference = next(iter(saved["batch_results"].values()))
        path = self.root / reference["file"]
        content = path.read_bytes()
        path.write_bytes(content.replace(b"item-", b"ITEM-"))
        with self.assertRaisesRegex(ValueError, "Prüfsumme"):
            mapping_checkpoint_data(1, saved, 6)

    def test_findings_remain_readable_and_are_merged_once_after_packet_execution(self):
        def assign(progress, context, batch):
            result = self.assign(progress, context, batch)
            result["findings"] = [
                {
                    "owner": "IMPLEMENTATION",
                    "page_id": "start",
                    "subject": "Hinweis",
                    "reason": "Original bleibt erhalten",
                    "next_action": "Original übernehmen",
                    "status": "DOCUMENTED",
                    "kind": "IMPLEMENTATION_NOTE",
                    "element_ids": [batch[0]["id"]],
                    "source_finding_id": "original-finding",
                }
            ]
            return result

        with patch("app.website_mapping_parallel.record_planning_findings") as record:
            self.run_batches(assign)
        self.assertEqual(record.call_count, 1)
        self.assertEqual(len(record.call_args.args[2]), 3)
        saved = self.progress.state["website_planning"]["MAPPING"]
        findings = mapping_checkpoint_data(1, saved, 6)["findings"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["element_ids"], ["item-0", "item-16", "item-8"])
        self.assertEqual(findings[0]["reported_by"], "MAPPING")
        self.assertEqual(findings[0]["round"], 1)
        self.assertTrue(findings[0]["id"])
