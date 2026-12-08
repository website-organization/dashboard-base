import json
from copy import deepcopy
from pathlib import Path

from app.admin_change_plan import validate_change_plan
from app.admin_change_workspace import AdminChangeWorkspace
from app.admin_media_access import AdminMediaAccess
from app.admin_media_references import prepare_media_references
from app.build_artifact_files import write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class AdminMediaReferenceCases(AdminChangePhaseCase):
    def test_planning_validates_references_and_keeps_old_plans_usable(self):
        workspace = AdminChangeWorkspace(build_artifact_directory(self.build.id), self.owner.slug)
        plan = validate_change_plan(self.plan, True, workspace)
        self.assertEqual(plan["media_goals"][0]["references"], [])
        self.assertNotIn("references", self.plan["media_goals"][0])
        plan["media_goals"][0]["references"] = ["original.png"]
        self.assertEqual(validate_change_plan(plan, True, workspace)["media_goals"][0]["references"], ["original.png"])
        for references in (["missing.png"], ["../foreign.png"], ["first.css"], ["first.webp"], ["original.png", "original.png"]):
            with self.subTest(references=references), self.assertRaises(ValueError):
                invalid = deepcopy(plan)
                invalid["media_goals"][0]["references"] = references
                validate_change_plan(invalid, True, workspace)

    def test_runner_supplies_references_to_the_model_and_preserves_every_reference(self):
        names = ["reference-a.png", "reference-b.png", "reference-c.png"]
        for name in names:
            path = self.site / name
            write_artifact_file(path, self.original)
            path.chmod(0o644)
        self.plan["media_goals"][0]["references"] = names
        original_medium = self.medium
        seen = []

        def medium(configuration, access, objective, prompt, update):
            if access.original is not None:
                manifest = json.loads(access.call("list_medium_references", {})[0]["text"])
                self.assertEqual([entry["source"] for entry in manifest], names)
                self.assertIn('"id": "reference-1"', prompt)
                for entry in manifest:
                    for key in (entry["id"], entry["source"]):
                        result = access.call("inspect_medium", {"variant": key})
                        self.assertEqual(result[0]["type"], "inputImage")
                        metadata = json.loads(result[-1]["text"])
                        self.assertEqual((metadata["width"], metadata["height"]), (40, 30))
                    for tool in ("select_medium", "prepare_medium"):
                        with self.assertRaises(ValueError):
                            access.call(tool, {"variant": entry["id"]})
                self.assertEqual(access.variants, [])
                seen.extend(manifest)
            else:
                self.assertEqual(access.call("list_medium_references", {})[0]["text"], "[]")
            return original_medium(configuration, access, objective, prompt, update)

        self.medium = medium
        self.run_workflow()
        self.assertEqual(len(seen), 3)
        for name in names:
            self.assertEqual((self.site / name).read_bytes(), self.original)
        record = next(entry for entry in self.progress.state["media_preparation"]["media"].values() if entry.get("references"))
        self.assertEqual(len(record["references"]), 3)
        self.assertEqual(record["status"], "COMPLETED")

    def test_reference_snapshots_are_isolated_and_modified_snapshots_are_rejected(self):
        directory = build_artifact_directory(self.build.id) / "reference-test"
        directory.mkdir(mode=0o700)
        task = {**self.plan["media_goals"][0], "references": ["original.png"]}
        references = prepare_media_references(task, self.site, directory)
        access = AdminMediaAccess(directory, self.site / "original.png", lambda **values: None, [], task, references)
        write_artifact_file(self.site / "original.png", b"changed website file")
        self.assertEqual(access.call("inspect_medium", {"variant": "reference-1"})[0]["type"], "inputImage")
        write_artifact_file(Path(references[0]["path"]), b"changed reference")
        with self.assertRaisesRegex(ValueError, "verändert"):
            access.call("inspect_medium", {"variant": "reference-1"})
        self.assertEqual(len(access.references), 1)
        (self.site / "symlink.png").symlink_to(self.site / "original.png")
        with self.assertRaisesRegex(ValueError, "unverknüpfte"):
            prepare_media_references({"references": ["symlink.png"]}, self.site, directory)
