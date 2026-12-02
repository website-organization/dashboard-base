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
from app.assessment_context import contextual_assessment
from app.assessment_documents import prepare_assessment_documents, timeout_delivery_summary
from app.assessment_images import verify_assessment_images
from app.job_process import wait_job_process
from app.media_formats import verified_image

maximum_assessment_bytes = 64 * 1024 * 1024


def assess_source_functions(prompt, schema, images=(), document_input=False, *, optional_documents=None):
    prompt = contextual_assessment(prompt)
    encoded = json.dumps(prompt, ensure_ascii=False, separators=(",", ":")).encode()
    if len(encoded) > maximum_assessment_bytes:
        raise CodexExecutionError("Originalfunktionsprüfung benötigt getrennte vollständige Planungsbereiche")
    if len(images) > 8 or sum(map(len, images)) > 8 * 1024 * 1024:
        raise CodexExecutionError("Originalfunktionsprüfung überschreitet acht Bildreferenzen oder 8 MiB")
    configuration = current_app.config
    binary = shutil.which(configuration["CODEX_BINARY"])
    if not binary:
        raise CodexUnavailable("Codex CLI für unabhängige Originalfunktionsprüfung fehlt")
    with TemporaryDirectory(prefix="source-functions-", dir=configuration["WEBSITE_RUNNER_DIRECTORY"]) as directory:
        root = Path(directory)
        schema_file, output = root / "schema.json", root / "result.json"
        schema_file.write_text(json.dumps(schema))
        schema_file.chmod(0o600)
        references = []
        for index, content in enumerate(images):
            extension, _, _ = verified_image(content)
            path = root / f"original-{index}{extension}"
            path.write_bytes(content)
            path.chmod(0o600)
            references.append(path)
        command = codex_command(binary, SimpleNamespace(root=root), schema_file, output, references)
        bundle = None
        if document_input or optional_documents or prompt.get("required_image_inspection") is True or len(encoded) > 1048576:
            encoded, command, bundle = prepare_assessment_documents(
                root, prompt, command, references, optional_documents=optional_documents, allow_inline=not document_input and len(encoded) <= 1048576
            )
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
                wait_job_process(process, configuration["CODEX_TIMEOUT"], encoded)
            except BaseException as error:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
                if isinstance(error, subprocess.TimeoutExpired):
                    raise CodexTimeout(
                        "Unabhängige Originalfunktionsprüfung überschreitet das Zeitlimit" + timeout_delivery_summary(bundle)
                    ) from None
                raise
            if process.returncode:
                raise cli_failure(diagnostics)
        if output.is_symlink() or not output.is_file() or output.stat().st_uid != os.geteuid() or output.stat().st_size > 262144:
            raise CodexExecutionError("Begrenztes eigenes Originalfunktions-Prüfprogramm fehlt")
        if bundle is not None:
            bundle.verify_delivery(prompt)
            verify_assessment_images(bundle, prompt.get("required_image_inspection") is True)
        try:
            return json.loads(output.read_text())
        except (ValueError, UnicodeError):
            raise CodexExecutionError("Originalfunktions-Prüfprogramm ist kein gültiges JSON") from None
