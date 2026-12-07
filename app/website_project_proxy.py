import http.client
import select
import socket

from app.website_project_preview import live_project_endpoint


def deliver_live_project(handler, slug):
    port = live_project_endpoint(slug)
    if port is None:
        handler.send_error(503)
        return
    if handler.headers.get("Upgrade", "").lower() == "websocket":
        proxy_project_websocket(handler, port)
        return
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        headers = {"Host": "127.0.0.1:" + str(port)}
        for name in ("Accept", "Accept-Encoding", "If-None-Match", "If-Modified-Since", "Range", "If-Range"):
            if handler.headers.get(name):
                headers[name] = handler.headers[name]
        connection.request(handler.command, handler.path, headers=headers)
        response = connection.getresponse()
        body = response.read()
        handler.send_response(response.status)
        for name, value in response.getheaders():
            if name.lower() not in {"connection", "transfer-encoding", "content-length"}:
                handler.send_header(name, value)
        handler.send_header("Content-Length", str(len(body)))
        if not response.getheader("Cache-Control"):
            handler.send_header("Cache-Control", "no-cache")
        handler.end_headers()
        if handler.command != "HEAD":
            handler.wfile.write(body)
    finally:
        connection.close()


def proxy_project_websocket(handler, port):
    with socket.create_connection(("127.0.0.1", port), timeout=20) as upstream:
        headers = [f"GET {handler.path} HTTP/1.1", "Host: 127.0.0.1:" + str(port), "Upgrade: websocket", "Connection: Upgrade"]
        for name in ("Sec-WebSocket-Key", "Sec-WebSocket-Version", "Sec-WebSocket-Protocol", "Origin"):
            if handler.headers.get(name):
                headers.append(name + ": " + handler.headers[name])
        upstream.sendall(("\r\n".join(headers) + "\r\n\r\n").encode("latin-1"))
        while True:
            ready, _, _ = select.select([handler.connection, upstream], [], [], 30)
            if not ready:
                continue
            for source in ready:
                data = source.recv(65536)
                if not data:
                    return
                (upstream if source is handler.connection else handler.connection).sendall(data)
