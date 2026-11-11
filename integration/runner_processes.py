import json
import os
import sys
from unittest.mock import patch

from app.runner_commands import RunnerCommandError, RunnerCommandTimeout, command_environment, run_command
from integration.process_fixtures import NativeProcessCase, descendant_program


class ActualRunnerProcessCases(NativeProcessCase):
    def test_actual_child_receives_private_working_directory_umask_and_closed_stdin(self):
        result = json.loads(
            self.python(
                "import json,os,pathlib,sys\n"
                'path=pathlib.Path("own-created.txt")\n'
                'path.write_text("Own exact bytes")\n'
                'print(json.dumps({"cwd":os.getcwd(),"mode":path.stat().st_mode&0o777,"stdin":sys.stdin.read()}))\n'
            )
        )
        self.assertEqual(result, {"cwd": str(self.directory), "mode": 0o600, "stdin": ""})
        self.assertEqual((self.directory / "own-created.txt").read_bytes(), b"Own exact bytes")

    def test_runner_environment_does_not_inherit_service_credentials_or_git_overrides(self):
        with patch.dict(os.environ, {"OWN_RUNNER_SECRET": "own-sentinel", "GIT_SSH_COMMAND": "own-forbidden", "SSL_CERT_FILE": "/own-ca"}):
            environment = command_environment(self.home)
        self.assertEqual(environment["HOME"], str(self.home))
        self.assertEqual(environment["GIT_CONFIG_GLOBAL"], "/dev/null")
        self.assertEqual(environment["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(environment["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(environment["SSL_CERT_FILE"], "/own-ca")
        self.assertNotIn("OWN_RUNNER_SECRET", environment)
        self.assertNotIn("GIT_SSH_COMMAND", environment)
        observed = run_command(
            [sys.executable, "-c", 'import os;print("OWN_RUNNER_SECRET" in os.environ or "GIT_SSH_COMMAND" in os.environ)'],
            self.directory,
            environment,
        )
        self.assertEqual(observed.strip(), "False")

    def test_actual_stdout_at_exact_byte_limit_and_invalid_utf8_are_not_truncated_successes(self):
        for size in [65535, 65536, 65537]:
            with self.subTest(size=size):
                if size > 65536:
                    with self.assertRaisesRegex(RunnerCommandError, "Werkzeugausgabe zu groß"):
                        self.python(f'import sys;sys.stdout.buffer.write(b"x"*{size})')
                else:
                    self.assertEqual(self.python(f'import sys;sys.stdout.buffer.write(b"x"*{size})'), "x" * size)
        with self.assertRaisesRegex(RunnerCommandError, "nicht UTF-8"):
            self.python('import sys;sys.stdout.buffer.write(b"\\xff")')

    def test_actual_failed_process_keeps_bounded_private_diagnostics_and_sanitized_public_error(self):
        program = (
            'import sys\nsys.stdout.buffer.write(b"own-sensitive-stdout"+b"x"*40000)\n'
            'sys.stderr.buffer.write(b"own-sensitive-stderr"+b"y"*40000)\nraise SystemExit(3)'
        )
        with self.assertRaises(RunnerCommandError) as failed:
            self.python(program)
        self.assertNotIn("own-sensitive", str(failed.exception))
        parts = failed.exception.diagnostics.split("\n")
        self.assertEqual([len(part) for part in parts], [32768, 32768])
        self.assertTrue(parts[0].startswith("own-sensitive-stdout"))
        self.assertTrue(parts[1].startswith("own-sensitive-stderr"))

    def test_missing_executable_and_working_directory_leave_no_output_handles(self):
        before = len(os.listdir("/proc/self/fd"))
        for index in range(16):
            with self.subTest(index=index), self.assertRaises(RunnerCommandError):
                run_command([str(self.directory / "own-missing-executable")], self.directory, self.environment)
        with self.assertRaises(RunnerCommandError):
            run_command([sys.executable, "-c", 'print("must not execute")'], self.directory / "missing", self.environment)
        self.assertEqual(len(os.listdir("/proc/self/fd")), before)

    def test_actual_timeout_terminates_parent_and_its_own_descendant_process_group(self):
        with self.assertRaises(RunnerCommandTimeout):
            self.python(descendant_program(), timeout=3)
        self.own_children(self.directory / "own-children.json")

    def test_actual_interrupt_is_reraised_only_after_own_descendant_group_is_terminated(self):
        setup = "from app.runner_commands import run_command\nprogram=" + repr(descendant_program())
        self.interrupted(setup, 'run_command([sys.executable,"-c",program],Path.cwd(),dict(os.environ),timeout=60)')
        self.own_children(self.directory / "own-children.json")
