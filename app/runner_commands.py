import os
import signal
import subprocess
from contextlib import suppress
from tempfile import TemporaryFile

from app.job_process import wait_job_process


class RunnerCommandError(RuntimeError):
    def __init__(self, message, diagnostics=""):
        super().__init__(message)
        self.diagnostics = diagnostics


class RunnerCommandTimeout(RunnerCommandError):
    pass


def command_environment(home):
    environment = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(home),
        "LANG": "C.UTF-8",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Website Runner",
        "GIT_AUTHOR_EMAIL": "runner@bievjucs-websites.de",
        "GIT_COMMITTER_NAME": "Website Runner",
        "GIT_COMMITTER_EMAIL": "runner@bievjucs-websites.de",
    }
    for name in ["SSL_CERT_FILE", "SSL_CERT_DIR"]:
        if os.environ.get(name):
            environment[name] = os.environ[name]
    return environment


def run_command(arguments, directory, environment, timeout=120, *, pass_fds=()):
    with TemporaryFile() as output, TemporaryFile() as diagnostics:
        try:
            process = subprocess.Popen(
                arguments,
                cwd=directory,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=diagnostics,
                start_new_session=True,
                umask=0o077,
                pass_fds=pass_fds,
            )
        except OSError:
            raise RunnerCommandError("Runner-Werkzeug nicht verfügbar") from None
        try:
            wait_job_process(process, timeout)
        except BaseException as error:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
            if isinstance(error, subprocess.TimeoutExpired):
                raise RunnerCommandTimeout("Runner-Schritt überschreitet das Zeitlimit") from None
            raise
        if process.returncode:
            output.seek(0)
            diagnostics.seek(0)
            details = output.read(32768).decode("utf-8", errors="replace") + "\n" + diagnostics.read(32768).decode("utf-8", errors="replace")
            raise RunnerCommandError("Runner-Schritt fehlgeschlagen; sensible Werkzeugausgabe unterdrückt", details)
        if output.tell() > 65536:
            raise RunnerCommandError("Runner-Werkzeugausgabe zu groß")
        output.seek(0)
        try:
            return output.read().decode("utf-8")
        except UnicodeError:
            raise RunnerCommandError("Runner-Werkzeugausgabe ist nicht UTF-8") from None
