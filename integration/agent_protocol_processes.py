import hashlib
from io import BytesIO

from PIL import Image

from app.agent_clarification import AgentClarification
from app.agent_errors import CodexTimeout
from app.agent_files import AgentFileError, AgentResponseError
from integration.agent_process_fixture import NativeAgentCase


class ActualAgentProtocolProcessCases(NativeAgentCase):
    def test_preexisting_linked_protocol_files_cannot_overwrite_protected_data(self):
        protected = self.directory / "own-protected.json"
        protected.write_text("Own protected bytes")
        for name in ["agent-schema.json", "agent-result.json"]:
            path = self.workspace.root / name
            path.symlink_to(protected)
            with self.subTest(name=name), self.assertRaises(AgentFileError):
                self.generate()
            self.assertEqual(protected.read_text(), "Own protected bytes")
            self.assertFalse((self.directory / "observed.json").exists())
            path.unlink()

    def test_actual_tool_workspace_mutation_is_detected_and_never_returned_as_changes(self):
        self.configure(mode="mutate")
        with self.assertRaises(AgentFileError):
            self.generate()
        self.assertEqual((self.workspace.site / "index.html").read_text(), "Own forbidden mutation")

    def test_actual_portal_question_and_forbidden_paths_use_existing_response_validation(self):
        self.brief.update(portal_request=True, update_request_id=1)
        self.configure(response={"files": [], "delete": [], "media": [], "question": " Welche Farbe? "})
        with self.assertRaises(AgentClarification) as question:
            self.generate()
        self.assertEqual(question.exception.question, "Welche Farbe?")
        for path in ["../other/index.html", "all_websites/foreign/index.html", "package.json"]:
            self.configure(response={"files": [{"path": path, "content": "Own forbidden"}], "delete": [], "media": [], "question": None})
            with self.subTest(path=path), self.assertRaises(AgentResponseError):
                self.generate()
        self.assertEqual((self.workspace.site / "index.html").read_text(), "Own original website")

    def test_actual_agent_timeout_terminates_own_descendant_without_answer_success(self):
        self.configure(mode="timeout")
        with self.assertRaises(CodexTimeout):
            self.generate(timeout=15)
        self.own_children(self.directory / "own-children.json")
        self.assertFalse((self.workspace.root / "agent-result.json").exists())

    def test_actual_agent_interrupt_terminates_own_process_group_before_propagating(self):
        self.configure(mode="timeout")
        setup = (
            "from app.agent_cli import generate_changes\nfrom app.agent_workspace import AgentWorkspace\n"
            f"workspace=AgentWorkspace({str(self.directory / 'interrupt-workspace')!r},'own-agent')\n"
            "(workspace.site/'index.html').write_text('Own original website')\n"
        )
        operation = f"generate_changes(workspace,{self.brief!r},{str(self.binary)!r},{str(self.authentication)!r},timeout=60)"
        self.interrupted(setup, operation)
        self.own_children(self.directory / "own-children.json")

    def test_actual_image_arguments_require_matching_bytes_and_at_most_eight_images(self):
        image = BytesIO()
        Image.new("RGB", (8, 8), "blue").save(image, format="PNG")
        content = image.getvalue()
        attachments = []
        for index in range(9):
            name = f"own-image-{index}.png"
            (self.workspace.site / name).write_bytes(content)
            attachments.append({"path": name, "sha256": hashlib.sha256(content).hexdigest(), "content_type": "image/png"})
        self.brief.update(portal_request=True, update_request_id=1, mail_attachments=attachments[:8])
        self.configure(response={"files": [], "delete": [], "media": [], "question": None})
        self.assertEqual(self.generate(), {"files": [], "delete": [], "media": []})
        observed = self.observed()
        arguments = observed["arguments"]
        self.assertEqual(arguments.count("--image"), 8)
        self.assertEqual(
            [arguments[index + 1] for index, value in enumerate(arguments) if value == "--image"],
            [str(self.workspace.site / entry["path"]) for entry in attachments[:8]],
        )
        self.brief["mail_attachments"] = attachments
        with self.assertRaises(AgentFileError):
            self.generate()
        self.assertEqual(self.observed(), observed)
        self.brief["mail_attachments"] = [{**attachments[0], "sha256": "0" * 64}]
        with self.assertRaises(AgentFileError):
            self.generate()
        self.assertEqual(self.observed(), observed)
