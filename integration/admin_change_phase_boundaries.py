import base64
import json
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.admin_change_workflow import run_admin_change


class AdminPhaseBoundaries:
    def concurrent(self, name):
        with self.synchronization:
            self.active[name] += 1
            self.maximum[name] = max(self.maximum[name], self.active[name])
        self.barriers[name].wait(timeout=10)
        with self.synchronization:
            self.active[name] -= 1

    def assessment(self, prompt, schema, **options):
        if "existing_style" in schema["properties"]:
            self.seen.append(("design", deepcopy(prompt)))
            value = self.design
        elif "media_goals" in schema["properties"]:
            self.seen.append(("plan", deepcopy(prompt)))
            value = self.plan
        else:
            self.seen.append(("inspect", deepcopy(prompt)))
            value = {"answer": "Ja", "missing": []}
        options["response_observer"](json.dumps(value))
        return deepcopy(value)

    def medium(self, configuration, access, objective, prompt, update):
        self.concurrent("media")
        if access.original is not None:
            access.call("inspect_medium", {"variant": "original"})
            access.call("sharpen_medium", {"variant": "original", "radius": 1, "percent": 100, "threshold": 3})
        else:
            image = BytesIO()
            Image.new("RGB", (40, 30), "green").save(image, format="PNG")
            access.generated({"status": "completed", "result": base64.b64encode(image.getvalue()).decode()})
            access.call("prepare_medium", {"variant": "1"})
        identifier = access.variants[-1]["id"]
        access.call("select_medium", {"variant": identifier})
        return access.approved

    def implementation(self, configuration, workspace, access, objective, prompt, observe):
        self.concurrent("code")
        self.assertIn("design", access.inputs)
        self.assertNotIn("sharpen_website_image", {tool["name"] for tool in access.tools()})
        target = access.task["files"][0]
        asset = access.inputs["prepared_media"][0]["approved_path"] if access.inputs["prepared_media"] else "original.png"
        access.call("claim_files", {"paths": [target]})
        access.call("write_website_files", {"files": [{"path": target, "content": 'h1 { background: url("./' + asset + '"); }\n'}], "delete": []})
        return {"output": "Applied planned code", "validation": access.call("validate_implementation", {})}

    def run_workflow(self):
        with (
            patch("app.admin_change_trace.assess_source_functions", side_effect=self.assessment),
            patch("app.admin_change_media.run_media_goal", side_effect=self.medium),
            patch("app.admin_change_parallel.run_implementation_goal", side_effect=self.implementation),
            patch("app.admin_change_access.format_project_files"),
            patch("app.admin_change_workflow.clean_admin_changes", return_value={}),
            patch("app.admin_change_workflow.refresh_project_tools"),
            patch("app.admin_change_workflow.ensure_project_preview", return_value={}),
            patch("app.admin_change_workflow.WebsiteProjectRepository", return_value=SimpleNamespace(prepare=lambda: None)),
        ):
            return run_admin_change(self.progress)
