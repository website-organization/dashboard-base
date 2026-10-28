from flask import abort, request


def requested_page():
    try:
        page, size = int(request.args.get("page", 1)), int(request.args.get("page_size", 10))
    except ValueError:
        abort(400, "Gültige Seitennummer und Seitengröße erforderlich")
    if not 1 <= page <= 2147483647 or size not in {10, 20, 50}:
        abort(400, "Seitengröße muss 10, 20 oder 50 sein; Seitennummer muss positiv sein")
    return page, size
