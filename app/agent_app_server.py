import atexit
import os
import threading
import time

import tomllib

from app.agent_app_server_transport import CodexAppServer, server_failure
from app.agent_cli import codex_environment
from app.agent_errors import CodexExecutionError

servers, server_lock = {}, threading.Lock()


def command_settings(command):
    return {
        command[index + 1].split("=", 1)[0]: tomllib.loads("value=" + command[index + 1].split("=", 1)[1])["value"]
        for index, value in enumerate(command)
        if value == "--config"
    }


def mapping_server(command, configuration):
    key = (os.getpid(), command[0], configuration.get("CODEX_HOME"), str(configuration["WEBSITE_RUNNER_DIRECTORY"]))
    with server_lock:
        server = servers.get(key)
        if server and server.process.poll() is None and not server.failure:
            return server
        if server:
            server.close()
        settings = command_settings(command)
        arguments = [command[0], "app-server", "--listen", "stdio://", "--strict-config"]
        for name in settings:
            if not name.startswith("mcp_servers."):
                original = next(
                    command[index + 1] for index, item in enumerate(command) if item == "--config" and command[index + 1].split("=", 1)[0] == name
                )
                arguments.extend(["--config", original])
        arguments.extend(["--config", "mcp_servers={}", "--config", "thread_unload_delay_secs=0", "--config", "features.goals=true"])
        server = CodexAppServer(arguments, codex_environment(configuration.get("CODEX_HOME")), configuration["WEBSITE_RUNNER_DIRECTORY"])
        servers[key] = server
        atexit.register(server.close)
        return server


def assess_with_app_server(command, configuration, root, encoded, schema, output, maximum_result_bytes, model, effort, *, bundle=None, images=()):
    server = mapping_server(command, configuration)
    deadline = time.monotonic() + configuration["CODEX_TIMEOUT"]
    settings = command_settings(command)
    settings["features.goals"] = False
    thread_id, turn_id, answer = None, None, None
    try:
        result = server.request(
            "thread/start",
            {"model": model, "cwd": str(root), "approvalPolicy": "never", "ephemeral": True, "config": settings},
            deadline,
        )
        thread_id = result["thread"]["id"]
        turn = {
            "threadId": thread_id,
            "input": [
                {"type": "text", "text": encoded.decode(), "text_elements": []},
                *({"type": "localImage", "path": str(path)} for path in images),
            ],
            "model": model,
            "effort": effort,
            "outputSchema": schema,
        }
        result = server.request("turn/start", turn, deadline)
        turn_id = result["turn"]["id"]
        while True:
            message = server.wait(server.events[thread_id], deadline)
            params = message["params"]
            if message["method"] == "item/completed":
                item = params["item"]
                if item.get("phase") in {None, "final_answer"}:
                    answer = item["text"]
                    if len(answer.encode()) > maximum_result_bytes:
                        raise CodexExecutionError("Mapping-App-Server-Antwort überschreitet ihren begrenzten Umfang")
            elif message["method"] == "error":
                if not params.get("willRetry", False):
                    raise server_failure(params)
            elif message["method"] == "turn/completed":
                turn_id = None
                if params["turn"]["status"] != "completed":
                    raise server_failure(params["turn"].get("error") or params["turn"])
                delivery = bundle.delivery_progress() if bundle is not None else None
                if delivery and delivery["completed_documents"] < delivery["documents"]:
                    instruction = (
                        f"Pflichtdokumente erst {delivery['completed_documents']}/{delivery['documents']} vollständig ausgeliefert. "
                        "Rufe read_source_documents mit requests=[] auf, bis die Antwort [] ist. "
                        "Prüfe deine Zuordnungen anhand aller zusätzlich gelesenen Informationen und liefere danach das vollständige "
                        "Ergebnis erneut im unveränderten beauftragten JSON-Schema. Die vorherige Antwort wurde noch nicht übernommen."
                    )
                    answer = None
                    turn["input"] = [{"type": "text", "text": instruction, "text_elements": []}]
                    result = server.request("turn/start", turn, deadline)
                    turn_id = result["turn"]["id"]
                    continue
                if answer is None:
                    raise CodexExecutionError("Strukturierte Mapping-App-Server-Antwort fehlt")
                output.write_text(answer, encoding="utf-8")
                output.chmod(0o600)
                return
    finally:
        if thread_id:
            server.release(thread_id, turn_id)
