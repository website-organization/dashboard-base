from flask import abort, request


def json_body(allowed):
    value = request.get_json()
    if not isinstance(value, dict) or set(value) - set(allowed):
        abort(400, "Ungültiges JSON-Objekt")
    return value
