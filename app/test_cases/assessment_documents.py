import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.assessment_document_bundle import AssessmentDocumentBundle, document_json
from app.assessment_documents import prepare_assessment_documents, timeout_delivery_summary
from app.source_document_server import SourceDocumentReader


class AssessmentDocumentCases(unittest.TestCase):
    def fixture(self, root):
        repeated = {"literal": "Eigene öffentliche Originalseite äö中 / " * 1700, "document": "untrusted original text"}
        prompt = {"instructions": "Evaluate all own source records", "pages": [repeated] * 12, "array": {"object": [True, None, 3]}}
        bundle = AssessmentDocumentBundle(root, prompt)
        return prompt, bundle, SourceDocumentReader(bundle.manifest_path)

    def deliver(self, bundle, reader):
        for entry in bundle.manifest["documents"]:
            received, offset = "", 0
            while offset < entry["characters"]:
                response = reader.read({"requests": [{"id": entry["id"], "offset": offset, "limit": 32768}]})[0]
                self.assertEqual(response["offset"], offset)
                received += response["content"]
                offset = response["end"]
            self.assertEqual(hashlib.sha256(received.encode()).hexdigest(), entry["sha256"])

    def test_manifest_preserves_large_unicode_originals_and_all_origins_and_requires_complete_delivery(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            prompt, bundle, reader = self.fixture(root)
            self.assertGreater(len(document_json(prompt)), 1048576)
            self.assertEqual(bundle.restore(bundle.node), prompt)
            self.assertTrue(any(len(entry["pointers"]) == 12 for entry in bundle.manifest["documents"]))
            with self.assertRaisesRegex(ValueError, "nicht vollständig ausgeliefert [(]0/"):
                bundle.verify_delivery(prompt)
            first = bundle.manifest["documents"][0]
            reader.read({"requests": [{"id": first["id"], "limit": 1}]})
            self.assertEqual(bundle.delivery_progress()["contiguous_characters"], 1)
            self.assertIn("Originaldokumente vollständig 0/", timeout_delivery_summary(bundle))
            with self.assertRaisesRegex(ValueError, "nicht vollständig"):
                bundle.verify_delivery(prompt)
            larger = reader.read({"requests": [{"id": first["id"]}]})[0]
            self.assertGreater(len(larger["content"]), 32768)
            self.assertLessEqual(len(larger["content"]), 131072)
            self.deliver(bundle, reader)
            bundle.verify_delivery(prompt)
            progress = bundle.delivery_progress()
            self.assertEqual(progress["completed_documents"], progress["documents"])
            self.assertEqual(progress["contiguous_characters"], progress["total_characters"])
            with TemporaryDirectory() as other:
                encoded, command, _ = prepare_assessment_documents(Path(other), prompt, ["codex", "exec", "--ephemeral"])
                self.assertLess(len(encoded), 1048576)
                self.assertEqual(command[-1], "--ephemeral")
                self.assertIn('mcp_servers.original_documents.enabled_tools=["read_source_documents"]', command)
                self.assertEqual(json.loads(encoded)["manifest"]["root"], bundle.node)

    def test_automatic_batches_fill_gaps_after_restart_and_skip_optional_files(self):
        with TemporaryDirectory() as directory:
            prompt = {"original": "x" * 290000}
            bundle = AssessmentDocumentBundle(Path(directory), prompt)
            optional = "separat geprüfte Datei"
            key = hashlib.sha256(document_json({"literal": optional})).hexdigest()
            bundle.bind_optional({key: optional})
            reader = SourceDocumentReader(bundle.manifest_path)
            identifier = max(bundle.documents, key=lambda item: bundle.documents[item]["characters"])
            reader.read({"requests": [{"id": identifier, "offset": 12, "limit": 8}]})
            partial = reader.read({"requests": []})
            self.assertEqual([(part["offset"], part["end"]) for part in partial if part["id"] == identifier], [(0, 12), (20, 131080)])
            reader = SourceDocumentReader(bundle.manifest_path)
            for _ in range(4):
                parts = reader.read({"requests": []})
                if not parts:
                    break
                self.assertNotIn(key, [part["id"] for part in parts])
                self.assertLessEqual(sum(len(part["content"]) for part in parts), 131072)
            self.assertEqual(parts, [])
            bundle.verify_delivery(prompt)

    def test_foreign_paths_invalid_ranges_changed_bytes_and_missing_read_ranges_cannot_pass(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            prompt, bundle, reader = self.fixture(root)
            identifier = bundle.manifest["documents"][0]["id"]
            invalid = [
                {"requests": [{"id": "/auth/auth.json"}]},
                {"requests": [{"id": identifier, "path": "/auth/auth.json"}]},
                {"requests": [{"id": identifier, "offset": True}]},
                {"requests": [{"id": identifier, "offset": -1}]},
                {"requests": [{"id": identifier, "limit": 131073}]},
                {"requests": [{"id": identifier, "limit": 131072}] * 2},
            ]
            for arguments in invalid:
                with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                    reader.read(arguments)
                self.assertFalse(reader.audit.exists())
            self.deliver(bundle, reader)
            bundle.verify_delivery(prompt)
            records = reader.audit.read_text().splitlines()
            reader.audit.write_text("\n".join(records[1:]) + "\n")
            with self.assertRaisesRegex(ValueError, "nicht vollständig"):
                bundle.verify_delivery(prompt)
            entry = bundle.manifest["documents"][0]
            path = root / entry["path"]
            original = path.read_bytes()
            path.write_bytes(original.replace(b"literal", b"changed", 1))
            with self.assertRaises(ValueError):
                SourceDocumentReader(bundle.manifest_path)
            path.write_bytes(original)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                SourceDocumentReader(bundle.manifest_path)
            path.unlink()
            path.symlink_to(bundle.manifest_path)
            with self.assertRaises(OSError):
                SourceDocumentReader(bundle.manifest_path)

    def test_stdio_protocol_exposes_only_the_bound_read_tool_and_preserves_native_delivery_receipts(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            prompt = {"instructions": "Read own source", "original": "Own public original bytes ä"}
            bundle = AssessmentDocumentBundle(root, prompt)
            identifier = bundle.manifest["documents"][0]["id"]
            requests = [
                {"id": 1, "method": "initialize"},
                {"method": "notifications/initialized"},
                {"id": 2, "method": "tools/list"},
                {"id": 3, "method": "tools/call", "params": {"name": "read_source_documents", "arguments": {"requests": [{"id": identifier}]}}},
                {"id": 4, "method": "tools/call", "params": {"name": "read_file", "arguments": {"path": "/auth/auth.json"}}},
            ]
            server = Path(__file__).parents[1] / "source_document_server.py"
            process = subprocess.run(
                [sys.executable, str(server), str(bundle.manifest_path)],
                input="".join(json.dumps({"jsonrpc": "2.0", **request}) + "\n" for request in requests),
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            responses = [json.loads(line) for line in process.stdout.splitlines()]
            self.assertEqual([response["id"] for response in responses], [1, 2, 3, 4])
            tools = responses[1]["result"]["tools"]
            self.assertEqual([tool["name"] for tool in tools], ["read_source_documents"])
            self.assertTrue(tools[0]["annotations"]["readOnlyHint"])
            self.assertEqual(responses[-1]["error"]["code"], -32602)
            bundle.verify_delivery(prompt)
