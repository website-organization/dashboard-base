import json
import time
from contextlib import suppress
from datetime import UTC, datetime

from app.agent_app_server import command_settings, mapping_server
from app.agent_app_server_transport import server_failure
from app.agent_cli import codex_command
from app.agent_errors import CodexExecutionError, CodexUsageLimit
from app.goal_capacity import limited_goal
from app.website_goal_tools import goal_tools


@limited_goal
def run_implementation_goal(configuration, workspace, access, objective, prompt, observe):
    command = codex_command(configuration["CODEX_BINARY"], workspace, workspace.root / "goal-schema.json", workspace.root / "goal-output.txt")
    settings = command_settings(command)
    settings.update({"features.goals": True, "project_doc_max_bytes": 0})
    server = mapping_server(command, configuration)
    thread_id, turn_id = None, None
    timeout = configuration["CODEX_TIMEOUT"]

    def deadline():
        return time.monotonic() + timeout

    try:
        result = server.request(
            "thread/start",
            {
                "model": "gpt-6.1-sol",
                "cwd": str(workspace.site),
                "approvalPolicy": "never",
                "ephemeral": False,
                "config": settings,
                "dynamicTools": access.tools() if hasattr(access, "tools") else goal_tools(),
                "developerInstructions": prompt,
            },
            deadline(),
        )
        thread_id = result["thread"]["id"]
        goal = server.request("thread/goal/set", {"threadId": thread_id, "objective": objective, "status": "active", "origin": "user"}, deadline())
        observe({"thread_id": thread_id, "goal": goal["goal"], "status": "RUNNING"})
        instruction = objective
        scope_reminded = False
        while True:
            observe({"turn_prompt": instruction, "turn_started_at": datetime.now(UTC).isoformat()})
            result = server.request(
                "turn/start",
                {
                    "threadId": thread_id,
                    "input": [{"type": "text", "text": instruction, "text_elements": []}],
                    "model": "gpt-6.1-sol",
                    "effort": "medium",
                },
                deadline(),
            )
            turn_id = result["turn"]["id"]
            answer = None
            while True:
                message = server.wait(server.events[thread_id], deadline())
                params = message["params"]
                if message["method"] == "item/tool/call":
                    tool_reply(server, message, access, observe)
                elif message["method"] == "thread/goal/updated":
                    observe({"goal": params.get("goal"), "status": "RUNNING"})
                elif message["method"] == "item/completed":
                    answer = params["item"].get("text", answer)
                elif message["method"] == "error" and not params.get("willRetry", False):
                    raise server_failure(params)
                elif message["method"] == "turn/completed":
                    turn_id = None
                    if params["turn"]["status"] != "completed":
                        raise server_failure(params["turn"].get("error") or params["turn"])
                    break
            goal = server.request("thread/goal/get", {"threadId": thread_id}, deadline())["goal"]
            observe({"turn_output": answer or "", "turn_finished_at": datetime.now(UTC).isoformat()})
            observe({"goal": goal, "output": answer})
            if goal and goal["status"] == "usageLimited":
                raise CodexUsageLimit("Umsetzungs-Goal hat das verfügbare Nutzungskontingent erreicht")
            code_only = getattr(access, "code_only", False)
            if goal and goal["status"] == "blocked" and code_only and access.validation and not scope_reminded:
                instruction = (
                    "Der Code ist bereits erfolgreich validiert. Eine Browserabnahme gehört nicht zu diesem Code-Goal. "
                    "Prüfe nur, ob deine beauftragte Codeänderung vollständig gespeichert ist, und schließe das Code-Goal dann als complete ab. "
                    "Ein fehlendes Browserwerkzeug ist kein Blocker dieses Goals."
                )
                scope_reminded = True
                server.request("thread/goal/set", {"threadId": thread_id, "status": "active", "origin": "user"}, deadline())
                continue
            if goal and goal["status"] == "complete":
                try:
                    validation = access.call("validate_implementation", {})
                except (ValueError, OSError, CodexExecutionError) as error:
                    instruction = "Das Goal ist noch nicht erfüllt. Korrigiere den Validierungsfehler: " + str(error)
                    server.request("thread/goal/set", {"threadId": thread_id, "status": "active", "origin": "user"}, deadline())
                    continue
                return {"goal": goal, "output": answer, "validation": validation, "files": sorted(access.written)}
            if not goal or goal["status"] in {"paused", "blocked", "usageLimited", "budgetLimited"}:
                raise CodexExecutionError("Umsetzungs-Goal nicht abgeschlossen: " + str(goal))
            instruction = (
                "Setze ausschließlich die Codeumsetzung fort. Behebe Werkzeugfehler und rufe validate_implementation auf. "
                "Nach erfolgreicher Codevalidierung abschließen; keine Browserabnahme in diesem Goal voraussetzen."
                if code_only
                else "Setze das aktive Goal fort. Behebe Werkzeugfehler und validiere deine aktuelle Seite vor dem Abschluss."
            )
    finally:
        access.claims.release(access.owner)
        if thread_id:
            with suppress(Exception):
                server.request("thread/goal/clear", {"threadId": thread_id}, time.monotonic() + 5, check=False)
            server.release(thread_id, turn_id)


def tool_reply(server, message, access, observe=None):
    params = message["params"]
    try:
        value = access.call(params["tool"], params["arguments"])
        success = True
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        value = {"error": str(error), "path": getattr(error, "path", None), "action": "Korrigiere den Fehler und versuche erneut zu schreiben."}
        success = False
    if observe and params["tool"] in {"write_website_files", "sharpen_website_image", "validate_implementation"}:
        observe({"files": sorted(access.written), "validation": {"status": "PASSED", **access.validation} if access.validation else None})
    server.send(
        {"id": message["id"], "result": {"success": success, "contentItems": [{"type": "inputText", "text": json.dumps(value, ensure_ascii=False)}]}}
    )
