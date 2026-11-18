import json
import os
import shutil
import signal
import subprocess
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from types import SimpleNamespace

from flask import current_app

from app.agent_cli import codex_command, codex_environment
from app.agent_errors import CodexExecutionError, CodexTimeout, CodexUnavailable, cli_failure


def assess_source_functions(prompt, schema):
    encoded = json.dumps(prompt, ensure_ascii=True).encode()
    if len(encoded) > 1048576:
        raise CodexExecutionError("Originalfunktionsprüfung überschreitet die begrenzte Auftragseingabe")
    configuration = current_app.config
    binary = shutil.which(configuration["CODEX_BINARY"])
    if not binary:
        raise CodexUnavailable("Codex CLI für unabhängige Originalfunktionsprüfung fehlt")
    with TemporaryDirectory(prefix="source-functions-", dir=configuration["WEBSITE_RUNNER_DIRECTORY"]) as directory:
        root = Path(directory)
        schema_file, output = root / "schema.json", root / "result.json"
        schema_file.write_text(json.dumps(schema))
        schema_file.chmod(0o600)
        command = codex_command(binary, SimpleNamespace(root=root), schema_file, output)
        with TemporaryFile() as diagnostics:
            process = subprocess.Popen(
                command,
                env=codex_environment(configuration.get("CODEX_HOME")),
                cwd=root,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=diagnostics,
                start_new_session=True,
            )
            try:
                process.communicate(encoded, timeout=configuration["CODEX_TIMEOUT"])
            except BaseException as error:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
                if isinstance(error, subprocess.TimeoutExpired):
                    raise CodexTimeout("Unabhängige Originalfunktionsprüfung überschreitet das Zeitlimit") from None
                raise
            if process.returncode:
                raise cli_failure(diagnostics)
        if output.is_symlink() or not output.is_file() or output.stat().st_uid != os.geteuid() or output.stat().st_size > 262144:
            raise CodexExecutionError("Begrenztes eigenes Originalfunktions-Prüfprogramm fehlt")
        try:
            return json.loads(output.read_text())
        except (ValueError, UnicodeError):
            raise CodexExecutionError("Originalfunktions-Prüfprogramm ist kein gültiges JSON") from None
