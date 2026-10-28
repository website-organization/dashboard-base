import base64
import hashlib
import json
import os
import secrets
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from app.gmail_credentials import gmail_scopes
from app.gmail_http import google_request, token_request
from app.mail_errors import MailConfigurationError
from app.mail_message import email_address


def desktop_client(location):
    try:
        path = Path(location)
        if path.stat().st_size > 65536:
            raise ValueError()
        value = json.loads(path.read_text())["installed"]
        fields = {name: value[name] for name in ("client_id", "client_secret")}
        if any(not isinstance(value, str) or not value.strip() for value in fields.values()):
            raise ValueError()
        if not fields["client_id"].endswith(".apps.googleusercontent.com"):
            raise ValueError()
        return fields
    except (OSError, ValueError, KeyError, TypeError):
        raise MailConfigurationError("Lesbare Google-OAuth-JSON für den Anwendungstyp Desktop erforderlich") from None


def authorization_url(client, server):
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    redirect = "http://127.0.0.1:" + str(server.server_port) + "/oauth2/callback"
    fields = {
        "client_id": client["client_id"],
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": " ".join(sorted(gmail_scopes)),
        "state": server.state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(fields), verifier, redirect


def authorized_credentials(client, code, verifier, redirect):
    token = token_request({**client, "code": code, "code_verifier": verifier, "redirect_uri": redirect, "grant_type": "authorization_code"})
    scopes = token.get("scope")
    if not isinstance(scopes, str) or not gmail_scopes <= set(scopes.split()):
        raise MailConfigurationError("Google hat nicht alle erforderlichen Gmail-Rechte freigegeben")
    refresh = token.get("refresh_token")
    if not isinstance(refresh, str) or not refresh.strip():
        raise MailConfigurationError("Google hat keinen dauerhaften Laufzeitzugang ausgestellt")
    authorized_at = datetime.now(UTC).isoformat(timespec="milliseconds")
    profile = google_request("https://gmail.googleapis.com/gmail/v1/users/me/profile", token=token["access_token"])
    history = profile.get("historyId")
    if not isinstance(history, str) or not history.isascii() or not history.isdecimal():
        raise MailConfigurationError("Google hat keinen gültigen Postfachstand geliefert")
    return {
        **client,
        "refresh_token": refresh,
        "scopes": sorted(gmail_scopes),
        "email": email_address(profile.get("emailAddress")),
        "initial_history_id": history,
        "authorized_at": authorized_at,
    }


def credential_destination(location):
    path = Path(location).absolute()
    repository = Path(__file__).resolve().parents[1]
    resolved = path.resolve()
    if resolved.is_relative_to(repository) and not resolved.is_relative_to(repository / ".local"):
        raise MailConfigurationError("Gmail-Zugang nur außerhalb des Repositorys oder im ignorierten .local-Verzeichnis speichern")
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise MailConfigurationError("Zieldatei muss neu sein und ihr Verzeichnis bereits existieren")
    return path


def save_credentials(location, credentials):
    destination = credential_destination(location)
    descriptor, temporary = tempfile.mkstemp(prefix=".gmail-", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "w") as output:
            output.write(json.dumps(credentials) + "\n")
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, destination)
    finally:
        Path(temporary).unlink()
