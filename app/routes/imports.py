import csv
import io

from flask import Blueprint, abort, g, jsonify, request

from app.access import require_role
from app.database import database
from app.models import AuditLog, Target

imports = Blueprint("imports", __name__, url_prefix="/api")
columns = ("url", "contact person", "email", "phone number")


@imports.post("/targets/import")
@require_role("ADMIN")
def import_targets():
    uploaded = request.files.get("file")
    if not uploaded:
        abort(400, "CSV-Datei fehlt")
    try:
        source = uploaded.read().decode("utf-8-sig")
        reader = csv.reader(io.StringIO(source, newline=""), strict=True)
        header = next(reader)
        if len(header) != 4 or set(header) != set(columns):
            abort(400, "CSV-Header muss url, contact person, email, phone number enthalten")
        targets = []
        for row in reader:
            if len(row) != 4:
                abort(400, "Jede CSV-Zeile muss exakt vier Felder enthalten")
            values = dict(zip(header, row, strict=True))
            targets.append(
                Target(url=values["url"], contact_person=values["contact person"], email=values["email"], phone_number=values["phone number"])
            )
    except (UnicodeDecodeError, csv.Error, StopIteration) as error:
        abort(400, f"Ungültige CSV: {type(error).__name__}")
    database.session.add_all(targets)
    database.session.add(AuditLog(actor_id=g.user.id, action="IMPORT_TARGETS", entity=str(len(targets))))
    database.session.commit()
    return jsonify(imported=len(targets)), 201
