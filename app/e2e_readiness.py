import os
import shutil
import stat
from pathlib import Path

from flask import current_app

from app.git_credential_helper import credential_response
from app.gmail_credentials import gmail_credentials
from app.mail_errors import MailConfigurationError


def readable_runtime_file(value, private=False):
    if not isinstance(value, (str, Path)) or not str(value).strip():
        return False
    try:
        path = Path(value)
        metadata = path.lstat()
        return bool(
            stat.S_ISREG(metadata.st_mode)
            and 0 < metadata.st_size <= 65536
            and os.access(path, os.R_OK)
            and (not private or metadata.st_uid == os.geteuid() and not metadata.st_mode & 0o077)
        )
    except (OSError, ValueError):
        return False


def writable_runner_directory(value):
    if not isinstance(value, (str, Path)) or not str(value).strip() or "\0" in str(value):
        return False
    try:
        target = path = Path(value)
        while not path.exists():
            if path.is_symlink() or path.parent == path:
                return False
            path = path.parent
        if path.is_symlink() or not path.is_dir() or not os.access(path, os.W_OK | os.X_OK):
            return False
        return path != target or path.stat().st_uid == os.geteuid()
    except (OSError, ValueError):
        return False


def runtime_git_ready(configuration):
    credential = configuration.get("WEBSITE_GIT_CREDENTIAL_FILE")
    identity, hosts = configuration.get("WEBSITE_GIT_KEY_FILE"), configuration.get("WEBSITE_GIT_HOSTS_FILE")
    if credential:
        if identity or hosts or configuration.get("WEBSITE_REPOSITORY_URL") != "https://github.com/website-organization/bievjucs-websites.git":
            return False
        try:
            request = "protocol=https\nhost=github.com\npath=website-organization/bievjucs-websites.git\n\n"
            return bool(credential_response(credential, "get", request))
        except (OSError, ValueError, TypeError):
            return False
    return bool(
        configuration.get("WEBSITE_REPOSITORY_URL") == "git@github.com:website-organization/bievjucs-websites.git"
        and readable_runtime_file(identity, private=True)
        and readable_runtime_file(hosts)
    )


def website_runtime_unavailable():
    try:
        gmail_credentials()
    except MailConfigurationError:
        return "Der Gmail-Laufzeitzugang für die echte Vorschau-Mail fehlt oder ist nicht lesbar beziehungsweise unvollständig."
    configuration = current_app.config
    if not writable_runner_directory(configuration.get("WEBSITE_RUNNER_DIRECTORY")):
        return "Der private Website-Arbeitsbereich fehlt oder kann durch den Runner nicht vorbereitet werden."
    binary = configuration.get("CODEX_BINARY")
    authentication = configuration.get("CODEX_HOME") or Path.home() / ".codex"
    if not isinstance(binary, str) or not binary.strip() or not shutil.which(binary):
        return "Die konfigurierte Codex-CLI ist nicht ausführbar."
    if (
        not isinstance(authentication, (str, Path))
        or not writable_runner_directory(authentication)
        or not readable_runtime_file(Path(authentication) / "auth.json", private=True)
    ):
        return "Die lokale ChatGPT-Anmeldekonfiguration für den Website-Runner fehlt oder ist nicht lesbar."
    if not runtime_git_ready(configuration):
        return "Der private Git-Zugang zum Website-Repository fehlt oder ist widersprüchlich konfiguriert."
    identity, hosts = configuration.get("WEBSITE_PUBLISH_KEY_FILE"), configuration.get("WEBSITE_PUBLISH_HOSTS_FILE")
    if (identity or hosts) and not (readable_runtime_file(identity, private=True) and readable_runtime_file(hosts)):
        return "Der konfigurierte Vorschau-Publisher benötigt einen lesbaren privaten Schlüssel und bekannte Hostschlüssel."
    return None
