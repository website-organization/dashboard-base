import json
import os
import shutil
import signal
import subprocess
import time
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from types import SimpleNamespace

from flask import current_app

from app.agent_cli import codex_command, codex_environment
from app.agent_errors import CodexExecutionError, CodexTimeout, CodexUnavailable, cli_failure
from app.image_job_output import native_image_result
from app.media_formats import verified_image


def image_quality_call(images, prompt, schema, generate=False):
    if not 1 <= len(images) <= 8 or sum(map(len, images)) > 40 * 1024 * 1024:
        raise CodexExecutionError("Bildprüfung benötigt höchstens acht Referenzen und 40 MiB")
    configuration = current_app.config
    binary = shutil.which(configuration["CODEX_BINARY"])
    if not binary:
        raise CodexUnavailable("Codex CLI für Bildvorbereitung fehlt")
    with TemporaryDirectory(prefix="source-image-", dir=configuration["WEBSITE_RUNNER_DIRECTORY"]) as directory:
        root = Path(directory)
        paths = []
        for index, content in enumerate(images):
            extension, _, _ = verified_image(content)
            path = root / f"reference-{index}{extension}"
            path.write_bytes(content)
            path.chmod(0o600)
            paths.append(path)
        schema_file, output = root / "schema.json", root / "result.json"
        schema_file.write_text(json.dumps(schema))
        schema_file.chmod(0o600)
        command = codex_command(binary, SimpleNamespace(root=root), schema_file, output, paths, image_generation=generate)
        if generate:
            command.insert(2, "--json")
        started = time.time()
        environment = codex_environment(configuration.get("CODEX_HOME"))
        with TemporaryFile() as diagnostics, TemporaryFile() as events:
            process = subprocess.Popen(
                command,
                env=environment,
                cwd=root,
                stdin=subprocess.PIPE,
                stdout=events if generate else subprocess.DEVNULL,
                stderr=diagnostics,
                start_new_session=True,
            )
            try:
                process.communicate(prompt.encode(), timeout=configuration["CODEX_TIMEOUT"])
            except BaseException as error:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
                if isinstance(error, subprocess.TimeoutExpired):
                    raise CodexTimeout("Bildvorbereitung überschreitet das Zeitlimit") from None
                raise
            if process.returncode:
                raise cli_failure(diagnostics)
            generated = native_image_result(events, environment["CODEX_HOME"], started) if generate else None
        if output.is_symlink() or not output.is_file() or output.stat().st_size > 32768:
            raise CodexExecutionError("Begrenzte strukturierte Bildprüfung fehlt")
        try:
            value = json.loads(output.read_text())
            return generated if generate else value
        except (ValueError, UnicodeError):
            raise CodexExecutionError("Bildprüfung liefert ungültige Metadaten") from None
