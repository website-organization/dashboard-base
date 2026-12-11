import json
import shutil
import time
from contextlib import suppress
from pathlib import Path
from types import SimpleNamespace

from app.agent_app_server import command_settings, mapping_server
from app.agent_app_server_transport import server_failure
from app.agent_cli import codex_command
from app.agent_errors import CodexExecutionError
from app.goal_capacity import limited_goal
from app.website_media_access import media_tools


@limited_goal
def run_media_goal(configuration, access, objective, prompt, observe):
    root = access.directory
    references = (
        "Das Original ist als Bild im Gespräch beigefügt. Verwende es als Gesprächsreferenz im Bildgenerierungswerkzeug mit "
        "num_last_images_to_include=1. Falls weitere Referenzbilder benötigt werden, betrachte sie mit inspect_medium und wähle "
        "stattdessen die kleinste Anzahl letzter Gesprächsbilder, die alle benötigten Referenzen umfasst. "
        "Verwende niemals referenced_image_paths und lade keine Bilddatei über einen lokalen Pfad im Bildgenerierungswerkzeug."
        if access.original is not None
        else (
            "Betrachte die benötigten Referenzbilder mit inspect_medium und nutze num_last_images_to_include für die kleinste "
            "Anzahl letzter Gesprächsbilder, die alle benötigten Referenzen umfasst. Verwende niemals referenced_image_paths."
            if getattr(access, "references", ())
            else "Erzeuge ein neues Bild ohne Originalreferenz. Lasse referenced_image_paths und num_last_images_to_include weg."
        )
    )
    command = codex_command(configuration["CODEX_BINARY"], SimpleNamespace(root=root), root / "schema.json", root / "output.txt")
    settings = command_settings(command)
    settings.update({"features.goals": False, "features.image_generation": True, "project_doc_max_bytes": 0})
    settings["permissions.website-agent.filesystem"] = {":root": "deny", ":minimal": "read", ":workspace_roots": {".": "write"}}
    server = mapping_server(command, configuration)
    thread_id, turn_id = None, None

    def deadline():
        return time.monotonic() + configuration["CODEX_TIMEOUT"]

    try:
        result = server.request(
            "thread/start",
            {
                "model": "gpt-6.1-terra",
                "cwd": str(root),
                "approvalPolicy": "never",
                "ephemeral": False,
                "config": settings,
                "dynamicTools": access.tools() if hasattr(access, "tools") else media_tools(),
                "developerInstructions": prompt + "\n" + references,
            },
            deadline(),
        )
        thread_id = result["thread"]["id"]
        instruction = (
            objective + "\nFühre genau einen Bildgenerierungsaufruf aus. Keine erneute Generierung oder Korrekturschleife. "
            "Nach der ersten Bildausgabe übernimmt der Runner Formatierung und Auswahl.\n" + references
        )
        inputs = [{"type": "text", "text": instruction, "text_elements": []}]
        if access.original is not None:
            inputs.append({"type": "localImage", "path": str(access.original_view())})
        observe(thread_id=thread_id, status="RUNNING", generation_attempts=1)
        result = server.request("turn/start", {"threadId": thread_id, "input": inputs, "model": "gpt-6.1-terra", "effort": "medium"}, deadline())
        turn_id = result["turn"]["id"]
        while True:
            message = server.wait(server.events[thread_id], deadline())
            params = message["params"]
            if message["method"] == "item/tool/call":
                reply_media_tool(server, message, access)
            elif message["method"] == "item/completed":
                item = params["item"]
                if item.get("type") == "imageGeneration" or item.get("kind") == "image_gen.generation":
                    access.generated(item)
                    identifier = access.variants[-1]["id"]
                    access.call("prepare_medium", {"variant": identifier})
                    access.call("select_medium", {"variant": access.variants[-1]["id"]})
                    observe(output="Ein KI-Bearbeitungsversuch abgeschlossen; Ergebnis zur Einbindung ausgewählt.")
                    return access.approved
                if item.get("type") == "agentMessage":
                    observe(output=item.get("text", ""))
            elif message["method"] == "error" and not params.get("willRetry", False):
                raise server_failure(params)
            elif message["method"] == "turn/completed":
                turn_id = None
                raise CodexExecutionError("Einziger Medienversuch ohne Bilddatei beendet; Original verwenden oder Ausfall dokumentieren")
    finally:
        if thread_id:
            with suppress(Exception):
                server.request("thread/goal/clear", {"threadId": thread_id}, time.monotonic() + 5, check=False)
            server.release(thread_id, turn_id)
            if configuration.get("CODEX_HOME"):
                cached = Path(configuration["CODEX_HOME"]) / "generated_images" / thread_id
                if cached.is_dir() and not cached.is_symlink() and cached.resolve() == cached:
                    shutil.rmtree(cached)


def reply_media_tool(server, message, access):
    params = message["params"]
    try:
        content, success = access.call(params["tool"], params["arguments"]), True
    except (ValueError, KeyError, TypeError, OSError) as error:
        content, success = [{"type": "inputText", "text": json.dumps({"error": str(error)})}], False
    server.send({"id": message["id"], "result": {"success": success, "contentItems": content}})
