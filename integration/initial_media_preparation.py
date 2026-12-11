import base64
import hashlib
from io import BytesIO
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.build_artifact_layout import build_artifact_directory
from app.job_media_preparation import media_preparation_image, public_media_preparation
from app.source_function_inventory import inventory_digest
from app.website_media_orders import mapping_media_orders, media_tasks, require_media_bindings
from app.website_media_phase import prepare_media_phase
from app.website_project_agents import phase_agent_instructions
from app.website_project_results import project_phase_directory
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class InitialMediaPreparationCases(AdminChangePhaseCase):
    def test_ten_enhancements_and_favicon_run_in_parallel_without_visual_or_resolution_gate(self):
        library, orders, originals = [], [], {}
        for index in range(10):
            output = BytesIO()
            Image.new("RGB", (40, 30), (index * 20, 0, 0)).save(output, format="PNG")
            path, url = f"image-{index}.png", f"https://example.org/image-{index}.png"
            content = output.getvalue()
            (self.site / path).write_bytes(content)
            originals[path] = content
            library.append({"path": path, "url": url})
            orders.append(
                {
                    "original_reference": str(index),
                    "source_urls": [url],
                    "action": "ENHANCE",
                    "instruction": "KI-Schärfung",
                    "expected_result": "Schärfer",
                    "placements": [],
                    "treatment": "IMPROVE",
                }
            )
        design = {"favicon": "Ein blaues geometrisches Praxissymbol"}
        orders += mapping_media_orders({}, {"items": []}, [], design)
        self.assertEqual(len(media_tasks(orders, library, self.site)), 11)
        self.assertEqual(len(media_tasks(orders + [orders[0]], library, self.site)), 11)
        extra = {**library[0], "path": "original.png", "url": "https://example.org/eleventh.png"}
        extra_tasks = media_tasks(orders + [{**orders[0], "source_urls": [extra["url"]]}], library + [extra], self.site)
        self.assertEqual(sum(not task.get("skip_reason") for task in extra_tasks), 11)
        stages = {
            name: {"round": 1, "status": "COMPLETED", "data": data, "data_sha256": inventory_digest(data)}
            for name, data in (("DESIGN", design), ("MAPPING", {"media_orders": orders}))
        }
        self.progress.state.update(website_planning=stages, media_library=library)
        self.progress.state["pipeline"].update(round=1, policy=6)
        root = project_phase_directory(build_artifact_directory(self.build.id), 1, 9, 6) / "eingabe"
        root.mkdir(parents=True, exist_ok=True)
        workspace = SimpleNamespace(site=self.site, root=root)
        workspace.receive_media = lambda files: [(self.site / name).write_bytes(content) for name, content in files.items()]
        (self.site / "assets").mkdir()
        barrier = Barrier(11, timeout=15)

        def generate(configuration, access, objective, prompt, observe):
            self.assertFalse(access.requires_review)
            self.assertNotIn("review_medium", {tool["name"] for tool in access.tools()})
            self.assertIn("select_medium", objective)
            self.assertNotIn("bewerte sie", prompt)
            if access.original:
                self.assertIn("2073600 echte Pixel", prompt)
                access.call("inspect_medium", {"variant": "original"})
            barrier.wait()
            for color in ("blue", "green"):
                output = BytesIO()
                Image.new("RGB", (40, 30) if access.original else (32, 32), color).save(output, format="PNG")
                access.generated({"status": "completed", "result": base64.b64encode(output.getvalue()).decode()})
            access.call("select_medium", {"variant": "2"})
            return access.approved

        with (
            patch("app.website_media_phase.prepare_project_materials"),
            patch("app.website_media_phase.run_round_action"),
            patch("app.website_media_phase.run_media_goal", side_effect=generate) as model,
            patch("app.website_media_phase.project_agent_instructions", return_value=phase_agent_instructions(9)),
            patch("app.website_media_parallel.record_round_action"),
            patch("app.website_media_parallel.check_process_job"),
        ):
            prepare_media_phase(self.progress, workspace)
            self.assertEqual(model.call_count, 11)
            prepare_media_phase(self.progress, workspace)
            self.assertEqual(model.call_count, 11)
        bindings = self.progress.state["prepared_media_bindings"]
        require_media_bindings(orders, bindings)
        self.assertEqual(len(bindings), 11)
        self.assertEqual(self.progress.state["media_preparation"]["model"], "gpt-6.1-terra")
        self.assertEqual(self.progress.state["media_preparation"]["parallelism"], 64)
        for path, content in originals.items():
            self.assertEqual((self.site / path).read_bytes(), content)
        exposed = public_media_preparation(self.build, self.progress.state)
        self.assertEqual(len(exposed), 11)
        self.assertEqual(sum(bool(medium["original_url"]) for medium in exposed), 10)
        for medium in exposed:
            self.assertEqual([variant["status"] for variant in medium["variants"]], ["GENERATED", "SELECTED"])
            self.assertEqual(medium["approved_variant"], "2")
            if medium["original_url"]:
                content, _ = media_preparation_image(self.build.id, medium["id"], "original")
                self.assertEqual(content, originals[medium["original_path"]])
            content, kind = media_preparation_image(self.build.id, medium["id"], "2")
            self.assertEqual(kind, "image/png")
            self.assertTrue(content)
        for record in self.progress.state["media_preparation"]["media"].values():
            selected = record["approved"]
            self.assertEqual(hashlib.sha256(Path(selected["path"]).read_bytes()).hexdigest(), selected["sha256"])
