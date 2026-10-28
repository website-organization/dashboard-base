import json
import stat
from pathlib import Path

from flask import current_app

from app.mail_errors import MailConfigurationError

gmail_scopes = {"https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.compose"}


def gmail_credentials():
    location = current_app.config.get("GMAIL_CREDENTIALS_FILE")
    if not location:
        raise MailConfigurationError("Gmail-Laufzeitzugang ist nicht eingerichtet")
    try:
        path = Path(location)
        attributes = path.stat()
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_mode & 0o137 or attributes.st_size > 65536:
            raise MailConfigurationError("Gmail-Konfiguration ist nicht ausreichend geschützt")
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        raise MailConfigurationError("Gmail-Konfiguration ist nicht lesbar") from None
    fields = ["client_id", "client_secret", "refresh_token", "email"]
    if not isinstance(value, dict) or any(not isinstance(value.get(name), str) or not value[name].strip() for name in fields):
        raise MailConfigurationError("Gmail-Konfiguration ist unvollständig")
    scopes = value.get("scopes")
    if not isinstance(scopes, list) or not all(isinstance(scope, str) for scope in scopes) or not gmail_scopes <= set(scopes):
        raise MailConfigurationError("Gmail-Rechte zum Lesen und Verwalten eigener Entwürfe fehlen")
    return value
