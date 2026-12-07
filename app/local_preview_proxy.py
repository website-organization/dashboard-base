import http.client


def preview_backend(handler, slug, destination):
    headers = {
        "X-Website-Slug": slug,
        "X-Website-Uri": handler.path,
        "X-Forwarded-Host": slug + ".preview.localhost:5443",
        "X-Forwarded-Proto": "https",
    }
    for name in ["Authorization", "Cookie", "Content-Type", "Origin"]:
        if handler.headers.get(name):
            headers[name] = handler.headers[name]
    length = int(handler.headers.get("Content-Length", "0"))
    if not 0 <= length <= 4096:
        raise ValueError("Lokaler Vorschau-Aufruf überschreitet die Anfragegrenze")
    body = handler.rfile.read(length) if length else None
    connection = http.client.HTTPConnection("127.0.0.1", 5000, timeout=15)
    try:
        method = handler.command if destination.startswith("/preview/") else "GET"
        connection.request(method, destination, body=body if method == "POST" else None, headers=headers)
        response = connection.getresponse()
        content = response.read(1048577)
        if len(content) > 1048576:
            raise ValueError("Lokale Vorschau-Antwort überschreitet die Antwortgrenze")
        return response.status, response.getheaders(), content
    finally:
        connection.close()


def forward_preview_response(handler, result):
    status, headers, content = result
    handler.send_response(status)
    for name, value in headers:
        if name.lower() in {
            "content-type",
            "set-cookie",
            "location",
            "x-website-release",
            "referrer-policy",
            "content-security-policy",
            "x-frame-options",
            "x-robots-tag",
        }:
            handler.send_header(name, value)
    handler.send_header("Content-Length", str(len(content)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(content)
