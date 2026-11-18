from flask import abort

from app.mail_errors import MailContextUnavailable
from app.mail_message import email_address


def form_fields(contract, supplied):
    allowed = {field["name"] for field in contract["fields"] if field.get("name") and not field.get("disabled")}
    if set(supplied) - allowed - {"website_url"}:
        abort(400, "Das Formular enthält unbekannte Eingabefelder.")
    values = {}
    for name in allowed - {"f_sicherheitscode"}:
        entries = supplied.getlist(name)
        fields = [field for field in contract["fields"] if field["name"] == name and not field.get("disabled")]
        if len(entries) > 1 or any(len(value) > (8000 if name == "nachricht" else 2000) or "\x00" in value for value in entries):
            abort(400, "Eine Eingabe ist zu lang oder nicht eindeutig.")
        value = entries[0] if entries else ""
        if any(field.get("required") for field in fields) and not value.strip():
            abort(400, "Bitte füllen Sie die Pflichtfelder aus.")
        selectable = {field.get("value", "on") for field in fields if field["type"] in {"radio", "checkbox", "submit"}}
        if selectable and value and value not in selectable:
            abort(400, "Eine Auswahl ist ungültig.")
        if value and (name == "email" or any(field["type"] == "email" for field in fields)):
            try:
                email_address(value)
            except MailContextUnavailable:
                abort(400, "Bitte prüfen Sie die E-Mail-Adresse.")
        if value:
            values[name] = value
    if not values or sum(len(value) for value in values.values()) > 16000:
        abort(400, "Bitte prüfen Sie die Formularangaben.")
    return values
