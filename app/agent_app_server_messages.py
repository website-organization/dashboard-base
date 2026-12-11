from queue import Queue

from app.agent_app_server_metrics import update_server_metrics


def abandon_response(server, method, params, message):
    result = message.get("result", {})
    if method == "thread/start" and "thread" in result:
        thread_id = result["thread"]["id"]
        server.send({"id": "release:" + thread_id, "method": "thread/unsubscribe", "params": {"threadId": thread_id}})
        with server.lock:
            server.events.pop(thread_id, None)
        update_server_metrics(server)
    elif method == "turn/start" and "turn" in result:
        turn_id = result["turn"]["id"]
        server.send({"id": "interrupt:" + turn_id, "method": "turn/interrupt", "params": {"threadId": params["threadId"], "turnId": turn_id}})


def dispatch_response(server, message):
    identifier = message.get("id")
    with server.lock:
        pending = server.pending.get(identifier)
        abandoned = server.abandoned.pop(identifier, None)
        if pending and pending[1] == "thread/start" and "result" in message:
            server.events[message["result"]["thread"]["id"]] = Queue()
        if pending:
            pending[0].put(message)
    if abandoned:
        abandon_response(server, *abandoned, message)
    if pending and pending[1] == "thread/start":
        update_server_metrics(server)


def dispatch_notification(server, message):
    if "id" in message:
        if message.get("method") == "item/tool/call":
            with server.lock:
                queue = server.events.get(message.get("params", {}).get("threadId"))
            if queue:
                queue.put(message)
                return
        server.send({"id": message["id"], "error": {"code": -32601, "message": "Client action is not permitted"}})
        return
    params, method = message.get("params", {}), message["method"]
    if method not in {"item/completed", "turn/started", "turn/completed", "error", "thread/goal/updated"}:
        return
    if method == "item/completed":
        item = params.get("item", {})
        if item.get("type") not in {"agentMessage", "imageGeneration"} and item.get("kind") != "image_gen.generation":
            return
    with server.lock:
        queue = server.events.get(params.get("threadId"))
    if queue:
        queue.put(message)
