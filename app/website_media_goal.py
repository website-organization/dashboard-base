import json
import shutil
import time
from contextlib import suppress
from pathlib import Path
from types import SimpleNamespace

from app.agent_app_server import command_settings, mapping_server
from app.agent_app_server_transport import server_failure
from app.agent_cli import codex_command
from app.agent_errors import CodexExecutionError, CodexUsageLimit
from app.goal_capacity import limited_goal
from app.website_media_access import media_tools


@limited_goal
def run_media_goal(configuration, access, objective, prompt, observe):
    root = access.directory
    command = codex_command(configuration["CODEX_BINARY"], SimpleNamespace(root=root), root / "schema.json", root / "output.txt")
    settings = command_settings(command)
    settings.update({"features.goals": True, "features.image_generation": True, "project_doc_max_bytes": 0})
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
                "developerInstructions": prompt,
            },
            deadline(),
        )
        thread_id = result["thread"]["id"]
        goal_objective = (
            objective
            if len(objective) <= 4000
            else (
                "Führe den vollständigen Medienauftrag und sämtliche Abnahmekriterien aus dem ersten Arbeitsauftrag und den "
                "Entwickleranweisungen aus. Erzeuge die beauftragte Bilddatei und wähle das Ergebnis mit den bereitgestellten Werkzeugen."
            )
        )
        goal = server.request(
            "thread/goal/set", {"threadId": thread_id, "objective": goal_objective, "status": "active", "origin": "user"}, deadline()
        )
        observe(thread_id=thread_id, goal=goal["goal"], status="RUNNING")
        instruction = objective
        first = True
        while True:
            inputs = [{"type": "text", "text": instruction, "text_elements": []}]
            if first and access.original is not None:
                inputs.append({"type": "localImage", "path": str(access.original_view())})
            first = False
            result = server.request("turn/start", {"threadId": thread_id, "input": inputs, "model": "gpt-6.1-terra", "effort": "medium"}, deadline())
            turn_id = result["turn"]["id"]
            answer = None
            while True:
                message = server.wait(server.events[thread_id], deadline())
                params = message["params"]
                if message["method"] == "item/tool/call":
                    reply_media_tool(server, message, access)
                elif message["method"] == "thread/goal/updated":
                    observe(goal=params.get("goal"))
                elif message["method"] == "item/completed":
                    item = params["item"]
                    if item.get("type") == "imageGeneration" or item.get("kind") == "image_gen.generation":
                        access.generated(item)
                    elif item.get("type") == "agentMessage":
                        answer = item.get("text", answer)
                elif message["method"] == "error" and not params.get("willRetry", False):
                    raise server_failure(params)
                elif message["method"] == "turn/completed":
                    turn_id = None
                    if params["turn"]["status"] != "completed":
                        raise server_failure(params["turn"].get("error") or params["turn"])
                    break
            if not getattr(access, "requires_review", True) and access.approved:
                observe(output=answer)
                return access.approved
            goal = server.request("thread/goal/get", {"threadId": thread_id}, deadline())["goal"]
            observe(goal=goal, output=answer)
            if goal and goal["status"] == "usageLimited":
                raise CodexUsageLimit("Medien-Goal hat das Nutzungskontingent erreicht")
            if goal and goal["status"] == "complete":
                if access.approved and (not getattr(access, "requires_review", True) or all(v["status"] != "UNREVIEWED" for v in access.variants)):
                    return access.approved
                instruction = (
                    "Es fehlt eine vollständige Bewertung aller Varianten oder ein freigegebenes Ergebnis. "
                    "Betrachte, prüfe und korrigiere die Bilder."
                )
                if not getattr(access, "requires_review", True):
                    instruction = "Erzeuge das beauftragte Bild und wähle das Ergebnis mit select_medium. Eine Bewertung ist nicht erforderlich."
                server.request("thread/goal/set", {"threadId": thread_id, "status": "active", "origin": "user"}, deadline())
                continue
            if not goal or goal["status"] in {"paused", "blocked", "usageLimited", "budgetLimited"}:
                raise CodexExecutionError("Medien-Goal nicht abgeschlossen: " + str(goal))
            reference = "Original und Varianten" if access.original is not None else "alle Varianten"
            instruction = "Setze das Medien-Goal fort. Betrachte " + reference + ", korrigiere und bewerte die vollständige Vorgabe."
            if not getattr(access, "requires_review", True):
                instruction = "Setze die beauftragte KI-Bearbeitung fort und wähle das Ergebnis mit select_medium. Keine Bewertung erforderlich."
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
