import json
import os
import shutil
import signal
import subprocess
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryFile

from app.agent_errors import CodexAuthenticationRequired, CodexExecutionError, CodexTimeout, CodexUnavailable, cli_failure
from app.agent_files import AgentFileError
from app.agent_images import image_inputs
from app.agent_prompt import agent_instructions
from app.agent_prompt_snapshot import prompt_snapshot
from app.agent_protocol import parse_response, response_schema
from app.assessment_documents import timeout_delivery_summary
from app.generation_input import generation_input, verify_generation_delivery
from app.goal_capacity import limited_goal
from app.job_process import wait_job_process


def codex_environment(authentication_directory=None):
    directory = Path(authentication_directory or os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()
    environment = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8", "CODEX_HOME": str(directory)}
    for name in ["CODEX_CA_CERTIFICATE", "SSL_CERT_FILE", "SSL_CERT_DIR"]:
        if os.environ.get(name):
            environment[name] = os.environ[name]
    return environment


def codex_command(binary, workspace, schema, output, images=(), *, model="gpt-6.1-sol", reasoning_effort="medium"):
    settings = [
        'forced_login_method="chatgpt"',
        'approval_policy="never"',
        "model_reasoning_effort=" + json.dumps(reasoning_effort),
        "project_doc_max_bytes=0",
        'web_search="disabled"',
        "features.shell_tool=false",
        "features.shell_snapshot=false",
        "features.apps=false",
        "features.image_generation=false",
        "apps._default.enabled=false",
        'default_permissions="website-agent"',
        'permissions.website-agent.filesystem={":root"="deny",":minimal"="read",":workspace_roots"={"."="read"}}',
        "permissions.website-agent.network.enabled=false",
    ]
    command = [binary, "exec", "--model", model, "--ignore-user-config", "--ephemeral", "--strict-config", "--skip-git-repo-check"]
    for setting in settings:
        command += ["--config", setting]
    for image in images:
        command += ["--image", str(image)]
    return command + ["--cd", str(workspace.root), "--color", "never", "--output-schema", str(schema), "--output-last-message", str(output), "-"]


@limited_goal
def generate_changes(workspace, brief, binary="codex", authentication_directory=None, timeout=240):
    executable = shutil.which(binary)
    if not executable:
        raise CodexUnavailable("Codex CLI fehlt")
    if type(timeout) is not int or not 15 <= timeout <= 900:
        raise ValueError("Agent-Zeitlimit muss zwischen 15 und 900 Sekunden liegen")
    environment = codex_environment(authentication_directory)
    status = subprocess.run(
        [executable, "--config", 'forced_login_method="chatgpt"', "login", "status"],
        env=environment,
        capture_output=True,
        timeout=15,
    )
    if status.returncode or b"chatgpt" not in (status.stdout + status.stderr).lower():
        raise CodexAuthenticationRequired("ChatGPT-Anmeldung erforderlich")
    original = workspace.fingerprint()
    instructions = agent_instructions(brief)
    pages = tuple((brief.get("generation_batch") or {}).get("paths", []))
    payload = {"instructions": instructions, "brief": brief, "website_files": prompt_snapshot(workspace, brief)}
    schema, output = workspace.root / "agent-schema.json", workspace.root / "agent-result.json"
    if schema.is_symlink() or output.is_symlink():
        raise AgentFileError("Agent-Protokolldateien dürfen keine Verknüpfungen sein")
    output.unlink(missing_ok=True)
    command = codex_command(executable, workspace, schema, output, image_inputs(workspace, brief))
    with generation_input(workspace, payload, command) as (prompt, command, bundle), TemporaryFile() as diagnostics:
        schema.write_text(json.dumps(response_schema(bool(brief.get("portal_request")), pages)))
        schema.chmod(0o600)
        process = subprocess.Popen(
            command,
            env=environment,
            cwd=workspace.root,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=diagnostics,
            start_new_session=True,
        )
        try:
            wait_job_process(process, timeout, prompt)
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
            raise CodexTimeout("Agent-Zeitlimit überschritten" + timeout_delivery_summary(bundle)) from None
        except BaseException:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
            raise
        failure = cli_failure(diagnostics) if process.returncode else None
        if failure is None:
            verify_generation_delivery(bundle, payload)
    if workspace.fingerprint() != original:
        raise AgentFileError("Agent hat Dateien außerhalb des Änderungsschemas verändert")
    if failure is not None:
        raise failure
    if not output.is_file() or output.is_symlink() or output.stat().st_size > 2 * 1024 * 1024:
        raise CodexExecutionError("Begrenzte strukturierte Agent-Antwort fehlt")
    output.chmod(0o600)
    try:
        response = json.loads(output.read_text())
    except (ValueError, UnicodeError):
        raise CodexExecutionError("Ungültige strukturierte Agent-Antwort") from None
    return parse_response(
        response,
        workspace.slug,
        bool(brief.get("portal_request")),
        pages,
        brief.get("original_website"),
        brief.get("page_routes"),
        independent=bool(getattr(workspace, "independent", False)),
    )
