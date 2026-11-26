import json
import os
import shutil
import stat
from unittest.mock import patch

from app.agent_errors import (
    CodexAuthenticationRequired,
    CodexConfigurationError,
    CodexExecutionError,
    CodexModelUnavailable,
    CodexUnavailable,
    CodexUsageLimit,
)
from integration.agent_process_fixture import NativeAgentCase


class ActualAgentProcessCases(NativeAgentCase):
    def test_actual_structured_process_keeps_workspace_private_and_enforces_runner_policy(self):
        before = self.workspace.fingerprint()
        with patch.dict(os.environ, {"OWN_RUNNER_SECRET": "own-sentinel"}):
            result = self.generate()
        self.assertEqual(result, {"files": [{"path": "index.html", "content": "Own generated website"}], "delete": [], "media": []})
        self.assertEqual(self.workspace.fingerprint(), before)
        observed = self.observed()
        self.assertEqual(observed["authentication"], str(self.authentication))
        self.assertFalse(observed["foreign_secret_present"])
        self.assertEqual(observed["cwd"], str(self.workspace.root))
        self.assertEqual(observed["prompt"]["brief"], self.brief)
        self.assertEqual(observed["prompt"]["website_files"], self.workspace.snapshot())
        arguments = observed["arguments"]
        self.assertEqual(arguments[arguments.index("--model") + 1], "gpt-6.1-sol")
        for value in [
            "--ignore-user-config",
            "--strict-config",
            "--ephemeral",
            'forced_login_method="chatgpt"',
            'approval_policy="never"',
            'model_reasoning_effort="medium"',
            'web_search="disabled"',
            "features.shell_tool=false",
            "features.apps=false",
            "features.image_generation=false",
            "permissions.website-agent.network.enabled=false",
            'permissions.website-agent.filesystem={":root"="deny",":minimal"="read",":workspace_roots"={"."="read"}}',
        ]:
            with self.subTest(policy=value):
                self.assertIn(value, arguments)
        for name in ["agent-schema.json", "agent-result.json"]:
            self.assertEqual(stat.S_IMODE((self.workspace.root / name).stat().st_mode), 0o600)
        schema = json.loads((self.workspace.root / "agent-schema.json").read_text())
        self.assertFalse(schema["additionalProperties"])

    def test_missing_binary_and_invalid_timeout_never_start_execution(self):
        from app.agent_cli import generate_changes

        with self.assertRaises(CodexUnavailable):
            generate_changes(self.workspace, self.brief, str(self.directory / "missing-own-cli"))
        for timeout in [None, True, 14, 901, "15"]:
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                self.generate(timeout=timeout)
        self.assertFalse((self.directory / "observed.json").exists())
        for timeout in [15, 900]:
            with self.subTest(timeout=timeout):
                self.assertEqual(self.generate(timeout=timeout)["files"][0]["path"], "index.html")

    def test_api_key_login_and_failed_authentication_are_not_chatgpt_success(self):
        for values in [{"login": "Logged in using API key"}, {"login_exit": 1}, {"login": ""}]:
            self.configure(**values)
            with self.subTest(values=values), self.assertRaises(CodexAuthenticationRequired):
                self.generate()
            self.assertFalse((self.directory / "observed.json").exists())
        self.assertEqual((self.workspace.site / "index.html").read_text(), "Own original website")

    def test_actual_cli_failures_are_classified_without_returning_private_diagnostics(self):
        for message, expected in [
            ("own-sensitive: 401 Unauthorized", CodexAuthenticationRequired),
            ("own-sensitive: quota exceeded", CodexUsageLimit),
            ("own-sensitive: model_not_found", CodexModelUnavailable),
            ("own-sensitive: failed to parse config", CodexConfigurationError),
            ("own-sensitive: unspecified tool failure", CodexExecutionError),
            ("not logged in" + "x" * 131073 + "own-sensitive: unspecified failure", CodexExecutionError),
        ]:
            self.configure(mode="failed", diagnostic=message)
            with self.subTest(category=expected.__name__, size=len(message)), self.assertRaises(expected) as failed:
                self.generate()
            self.assertNotIn("own-sensitive", str(failed.exception))
        self.assertEqual((self.workspace.site / "index.html").read_text(), "Own original website")

    def test_missing_linked_nonregular_and_malformed_responses_are_not_success(self):
        protected = self.directory / "own-protected.json"
        protected.write_bytes(b"Own protected bytes")
        protected.chmod(0o600)
        for mode in ["missing", "directory", "linked", "invalid-json", "invalid-unicode"]:
            output = self.workspace.root / "agent-result.json"
            if output.is_dir():
                shutil.rmtree(output)
            else:
                output.unlink(missing_ok=True)
            self.configure(mode=mode)
            with self.subTest(mode=mode), self.assertRaises(CodexExecutionError):
                self.generate()
            self.assertEqual(protected.read_bytes(), b"Own protected bytes")
            self.assertEqual(stat.S_IMODE(protected.stat().st_mode), 0o600)

    def test_actual_response_byte_limit_rejects_oversized_json_before_parsing(self):
        for size in [2 * 1024 * 1024 - 1, 2 * 1024 * 1024, 2 * 1024 * 1024 + 1]:
            self.configure(size=size)
            with self.subTest(size=size):
                if size > 2 * 1024 * 1024:
                    with self.assertRaises(CodexExecutionError):
                        self.generate()
                else:
                    self.assertEqual(self.generate()["files"][0]["content"], "Own generated website")
