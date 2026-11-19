from flask import abort, request
from werkzeug.datastructures import MultiDict


def supplied_form_fields():
    request.max_content_length = 32768
    if request.mimetype not in {"application/x-www-form-urlencoded", "application/json"}:
        abort(415)
    if not request.is_json:
        return request.form
    values = request.get_json()
    if not isinstance(values, dict) or any(not isinstance(value, str) for value in values.values()):
        abort(400)
    return MultiDict(values)
