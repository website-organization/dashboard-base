import json
import os
import signal
import subprocess
import threading
import time
from contextlib import ExitStack, contextmanager, suppress
from io import BytesIO
from queue import Empty, Queue
from tempfile import TemporaryFile

from app.agent_app_server_messages import abandon_response, dispatch_notification, dispatch_response
from app.agent_app_server_metrics import metrics_path, update_server_metrics
from app.agent_errors import CodexExecutionError, CodexTimeout, cli_failure
from app.job_process import check_process_job


def server_failure(value):
    raw = json.dumps(value, ensure_ascii=False).encode()
    failure = cli_failure(BytesIO(raw))
    message = value.get("message") if isinstance(value, dict) else None
    if type(failure) is CodexExecutionError and isinstance(message, str) and message.strip():
        return CodexExecutionError("Codex-Aufruf fehlgeschlagen: " + message[:2000])
    return failure


@contextmanager
def server_diagnostics():
    with TemporaryFile() as diagnostics:
        yield diagnostics


class CodexAppServer:
    def __init__(self, command, environment, directory):
        self.lock, self.writer = threading.Lock(), threading.Lock()
        self.pending, self.events, self.sequence, self.failure = {}, {}, 0, None
        self.abandoned = {}
        self.resources = ExitStack()
        self.diagnostics = self.resources.enter_context(server_diagnostics())
        self.process = subprocess.Popen(
            command,
            env=environment,
            cwd=directory,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.diagnostics,
            start_new_session=True,
        )
        self.metrics_path = metrics_path(directory, self.process.pid)
        update_server_metrics(self)
        threading.Thread(target=self.read, name="mapping-app-server", daemon=True).start()
        try:
            initialization = {"clientInfo": {"name": "website-runner", "version": "1"}, "capabilities": {"experimentalApi": True}}
            self.request("initialize", initialization, time.monotonic() + 30)
            self.send({"method": "initialized", "params": {}})
        except BaseException:
            self.close()
            raise

    def send(self, message):
        with self.writer:
            if self.failure:
                raise self.failure
            try:
                self.process.stdin.write(json.dumps(message, ensure_ascii=False).encode() + b"\n")
                self.process.stdin.flush()
            except (OSError, ValueError):
                raise CodexExecutionError("Mapping-App-Server-Verbindung wurde geschlossen") from None

    def wait(self, queue, deadline, check=True):
        while True:
            if check:
                check_process_job(cached=True)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CodexTimeout("Mapping-App-Server überschreitet das Zeitlimit")
            try:
                value = queue.get(timeout=min(1, remaining))
            except Empty:
                if self.failure:
                    raise self.failure from None
                continue
            if isinstance(value, BaseException):
                raise value
            return value

    def request(self, method, params, deadline, check=True):
        with self.lock:
            self.sequence += 1
            identifier, queue = self.sequence, Queue()
            self.pending[identifier] = (queue, method, params)
        response = None
        try:
            self.send({"id": identifier, "method": method, "params": params})
            response = self.wait(queue, deadline, check)
            if "error" in response:
                raise server_failure(response["error"])
            return response["result"]
        finally:
            with self.lock:
                self.pending.pop(identifier, None)
                queued = queue.get_nowait() if not queue.empty() else None
                if response is None and queued is None and method in {"thread/start", "turn/start"}:
                    self.abandoned[identifier] = (method, params)
            if response is None and isinstance(queued, dict):
                abandon_response(self, method, params, queued)

    def read(self):
        try:
            while line := self.process.stdout.readline(32 * 1024 * 1024):
                if not line.endswith(b"\n"):
                    raise CodexExecutionError("App-Server-Nachricht einschließlich Bildausgabe überschreitet 32 MiB")
                message = json.loads(line)
                if "method" not in message:
                    dispatch_response(self, message)
                else:
                    dispatch_notification(self, message)
            raise cli_failure(self.diagnostics)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            failure = error if isinstance(error, RuntimeError) else CodexExecutionError("Ungültiges Mapping-App-Server-Protokoll")
            with self.lock:
                self.failure = failure
                queues = [entry[0] for entry in self.pending.values()] + list(self.events.values())
            for queue in queues:
                queue.put(failure)

    def release(self, thread_id, turn_id):
        deadline = time.monotonic() + 5
        with suppress(Exception):
            if turn_id:
                self.request("turn/interrupt", {"threadId": thread_id, "turnId": turn_id}, deadline, check=False)
        with suppress(Exception):
            self.request("thread/unsubscribe", {"threadId": thread_id}, deadline, check=False)
        with self.lock:
            self.events.pop(thread_id, None)
        update_server_metrics(self)

    def close(self):
        if self.process.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait(timeout=5)
        self.resources.close()
        self.metrics_path.unlink(missing_ok=True)
