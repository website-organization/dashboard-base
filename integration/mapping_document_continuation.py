from collections import deque
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app.agent_app_server import assess_with_app_server
from app.agent_errors import CodexExecutionError, CodexTimeout
from app.assessment_document_bundle import AssessmentDocumentBundle, document_json
from app.source_document_server import SourceDocumentReader


class AssessmentServer:
    def __init__(self, responses, on_turn):
        self.responses, self.on_turn = responses, on_turn
        self.events, self.messages, self.calls, self.deadlines, self.released = {"mapping": object()}, deque(), [], [], []

    def request(self, method, params, deadline):
        self.calls.append((method, deepcopy(params)))
        self.deadlines.append(deadline)
        if method == "thread/start":
            return {"thread": {"id": "mapping"}}
        index = sum(name == "turn/start" for name, _ in self.calls) - 1
        self.on_turn(index)
        response = self.responses[index]
        if isinstance(response, Exception):
            self.messages.append(response)
        elif response is not None:
            self.messages.append({"method": "item/completed", "params": {"item": {"type": "agentMessage", "text": response}}})
        self.messages.append({"method": "turn/completed", "params": {"turn": {"status": "completed"}}})
        return {"turn": {"id": "turn-" + str(index)}}

    def wait(self, events, deadline):
        self.deadlines.append(deadline)
        message = self.messages.popleft()
        if isinstance(message, Exception):
            raise message
        return message

    def release(self, *arguments):
        self.released.append(arguments)


class MappingDocumentContinuationCases(TestCase):
    def assess(self, root, server, bundle):
        output = root / "result.json"
        with patch("app.agent_app_server.mapping_server", return_value=server):
            assess_with_app_server(
                [],
                {"CODEX_TIMEOUT": 30},
                root,
                b"Manifestierter Auftrag",
                {"type": "object"},
                output,
                1024,
                "gpt-6-luna",
                "high",
                bundle=bundle,
            )
        return output

    def test_partial_delivery_continues_in_the_same_thread_until_all_required_ranges_arrive(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            prompt = {"original": "x" * 300000}
            bundle = AssessmentDocumentBundle(root, prompt)
            reader = SourceDocumentReader(bundle.manifest_path)
            identifier = next(iter(bundle.documents))

            def on_turn(index):
                self.assertFalse((root / "result.json").exists())
                if index < 2:
                    reader.read({"requests": [{"id": identifier, "offset": index, "limit": 1}]})
                else:
                    while reader.read({"requests": []}):
                        pass

            server = AssessmentServer(['{"old":true}', '{"partial":true}', '{"mapping":"complete"}'], on_turn)
            output = self.assess(root, server, bundle)
            self.assertEqual(output.read_text(), '{"mapping":"complete"}')
            bundle.verify_delivery(prompt)
            turns = [params for method, params in server.calls if method == "turn/start"]
            self.assertEqual(len(turns), 3)
            self.assertEqual(sum(method == "thread/start" for method, _ in server.calls), 1)
            self.assertTrue(all(turn["threadId"] == "mapping" and turn["effort"] == "high" for turn in turns))
            self.assertTrue(all(turn["outputSchema"] == {"type": "object"} for turn in turns))
            self.assertIn("requests=[]", turns[1]["input"][0]["text"])
            self.assertEqual(len(set(server.deadlines)), 1)
            self.assertEqual(server.released, [("mapping", None)])

    def test_direct_input_and_optional_documents_do_not_trigger_continuations(self):
        for optional in (False, True):
            with self.subTest(optional=optional), TemporaryDirectory() as temporary:
                root = Path(temporary)
                bundle = AssessmentDocumentBundle(root, {"own": "input"}, inline=True) if optional else None
                if optional:
                    import hashlib

                    text = "Optionaler bereits geprüfter Originaltext"
                    identifier = hashlib.sha256(document_json({"literal": text})).hexdigest()
                    bundle.bind_optional({identifier: text})
                server = AssessmentServer(['{"mapping":"complete"}'], lambda index: None)
                self.assertTrue(self.assess(root, server, bundle).is_file())
                self.assertEqual(sum(method == "turn/start" for method, _ in server.calls), 1)

    def test_timeout_during_continuation_does_not_accept_the_previous_answer(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = AssessmentDocumentBundle(root, {"original": "x" * 300000})
            server = AssessmentServer(['{"old":true}', CodexTimeout("Bestehendes Zeitlimit")], lambda index: None)
            with self.assertRaises(CodexTimeout):
                self.assess(root, server, bundle)
            self.assertFalse((root / "result.json").exists())
            self.assertEqual(len(set(server.deadlines)), 1)
            self.assertEqual(server.released, [("mapping", "turn-1")])

    def test_continuation_without_a_new_answer_cannot_reuse_the_previous_answer(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = AssessmentDocumentBundle(root, {"original": "x" * 300000})
            reader = SourceDocumentReader(bundle.manifest_path)

            def on_turn(index):
                if index:
                    while reader.read({"requests": []}):
                        pass

            server = AssessmentServer(['{"old":true}', None], on_turn)
            with self.assertRaisesRegex(CodexExecutionError, "Antwort fehlt"):
                self.assess(root, server, bundle)
            self.assertFalse((root / "result.json").exists())
