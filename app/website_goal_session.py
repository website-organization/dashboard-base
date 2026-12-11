import json
import time
from contextlib import suppress
from datetime import UTC, datetime

from app.agent_app_server import command_settings, mapping_server
from app.agent_app_server_transport import server_failure
from app.agent_cli import codex_command
from app.agent_errors import CodexExecutionError, CodexUsageLimit
from app.goal_capacity import limited_goal
from app.goal_tool_dispatcher import GoalToolDispatcher
from app.website_goal_recovery import missing_page_tool_response, recheck_page, recover_page_tools
from app.website_goal_tools import goal_tools


@limited_goal
def run_implementation_goal(configuration, workspace, access, objective, prompt, observe):
    command = codex_command(configuration["CODEX_BINARY"], workspace, workspace.root / "goal-schema.json", workspace.root / "goal-output.txt")
    settings = command_settings(command)
    settings.update({"features.goals": True, "project_doc_max_bytes": 0})
    server = mapping_server(command, configuration)
    thread_id, turn_id, tools = None, None, None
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
        tools = GoalToolDispatcher(server, thread_id, lambda message: tool_reply(server, message, access, observe))
        goal = server.request("thread/goal/set", {"threadId": thread_id, "objective": objective, "status": "active", "origin": "user"}, deadline())
        observe({"thread_id": thread_id, "goal": goal["goal"], "status": "RUNNING"})
        scope_reminded = False
        page_rechecked = False
        tool_recoveries = 0
        finished, answer = False, None
        observe({"turn_prompt": objective, "turn_started_at": datetime.now(UTC).isoformat()})
        while True:
            message = server.wait(server.events[thread_id], deadline())
            params = message["params"]
            if message["method"] == "turn/started":
                turn_id, finished, answer = params["turn"]["id"], False, None
            elif message["method"] == "item/tool/call":
                tools.submit(message)
            elif message["method"] == "thread/goal/updated":
                observe({"goal": params.get("goal"), "status": "RUNNING"})
            elif message["method"] == "item/completed":
                answer = params["item"].get("text", answer)
            elif message["method"] == "error" and not params.get("willRetry", False):
                raise server_failure(params)
            elif message["method"] == "turn/completed":
                turn_id, finished = None, True
                if params["turn"]["status"] != "completed":
                    raise server_failure(params["turn"].get("error") or params["turn"])
                observe({"turn_output": answer or "", "turn_finished_at": datetime.now(UTC).isoformat()})
            if not finished or tools.busy():
                continue
            goal = server.request("thread/goal/get", {"threadId": thread_id}, deadline())["goal"]
            observe({"goal": goal, "output": answer})
            if goal and goal["status"] == "usageLimited":
                raise CodexUsageLimit("Umsetzungs-Goal hat das verfügbare Nutzungskontingent erreicht")
            code_only = getattr(access, "code_only", False)
            page_goal = hasattr(access, "page")
            instruction = None
            blocked = goal and goal["status"] == "blocked"
            if blocked and page_goal and tool_recoveries < 2:
                instruction = recover_page_tools(access, tools.outcomes(), observe)
                if instruction:
                    tool_recoveries += 1
                    page_rechecked = True
            if not instruction and blocked and not page_rechecked and missing_page_tool_response(access, answer):
                instruction = recheck_page(access, observe)
                page_rechecked = True
            elif not instruction and blocked and (code_only or page_goal) and access.validation and not scope_reminded and not page_rechecked:
                instruction = (
                    "Der Code ist bereits erfolgreich validiert. Eine Browserabnahme gehört nicht zu diesem Code-Goal. "
                    "Prüfe nur, ob deine beauftragte Codeänderung vollständig gespeichert ist, und schließe das Code-Goal dann als complete ab. "
                    "Ein fehlendes Browserwerkzeug ist kein Blocker dieses Goals."
                    if code_only
                    else "Die Seite ist bereits erfolgreich validiert. Integriere vorhandene form_materials. "
                    "Fehlende Formular-Backendanbindung oder Versandkonfiguration und nicht nachgewiesene Zustellung "
                    "dokumentierst du als Befund in deiner Abschlussantwort. Diese Punkte allein begründen kein blocked. "
                    "Sind die beauftragten Seitenänderungen gespeichert und validiert, schließe das Goal als complete ab. "
                    "Behaupte keine erfolgreiche Zustellung. Konkrete übrige Codefehler weiterhin beheben."
                )
                scope_reminded = True
            if instruction:
                finished = False
                server.request(
                    "thread/goal/set",
                    {"threadId": thread_id, "objective": objective + "\n" + instruction, "status": "active", "origin": "user"},
                    deadline(),
                )
                continue
            if goal and goal["status"] == "complete":
                try:
                    validation = access.call("validate_implementation", {})
                except (ValueError, OSError, CodexExecutionError) as error:
                    instruction = "Das Goal ist noch nicht erfüllt. Korrigiere den Validierungsfehler: " + str(error)
                    server.request(
                        "thread/goal/set",
                        {"threadId": thread_id, "objective": objective + "\n" + instruction, "status": "active", "origin": "user"},
                        deadline(),
                    )
                    continue
                return {"goal": goal, "output": answer, "validation": validation, "files": sorted(access.written)}
            if not goal or goal["status"] in {"paused", "blocked", "usageLimited", "budgetLimited"}:
                raise CodexExecutionError("Umsetzungs-Goal nicht abgeschlossen: " + str(goal))
    finally:
        if tools:
            tools.close()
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
    outcome = {"success": success}
    if isinstance(value, dict):
        outcome.update({key: value[key] for key in ("error", "busy", "claimed", "written", "status") if key in value})
    return outcome
