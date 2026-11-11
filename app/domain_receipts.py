import hashlib
import json
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flask import current_app

from app.database import database
from app.domain_requests import domain_object, domain_record_text
from app.hosting_paths import hosting_root
from app.models import HostingServer


class DomainReceiptError(RuntimeError):
    pass


def deployment_receipt(owner, record):
    directory = current_app.config.get("WEBSITE_DOMAIN_STATUS_DIRECTORY")
    if record.get("version") == 3:
        server = database.session.get(HostingServer, record["server_id"])
        if not server or server.role != "PRODUCTION":
            raise DomainReceiptError("Zugeordneter Hosting-Server für den Nachweis fehlt")
        directory = hosting_root(server) / "domain-status"
    expected_uid = current_app.config.get("WEBSITE_DOMAIN_RECEIPT_UID")
    if not directory or type(expected_uid) is not int or not re.fullmatch(r"[0-9a-f]{64}", owner):
        raise DomainReceiptError("Geschützter Domain-Deploymentnachweis ist nicht konfiguriert")
    root = Path(directory)
    if root.is_symlink() or not root.is_dir() or root.stat().st_uid != expected_uid or root.stat().st_mode & 0o022:
        raise DomainReceiptError("Domain-Deploymentnachweis hat kein vertrauenswürdiges Verzeichnis")
    try:
        descriptor = os.open(root / (owner + ".json"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError:
        raise DomainReceiptError("Domain-Deploymentnachweis ist nicht lesbar") from None
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != expected_uid or metadata.st_mode & 0o022 or metadata.st_size > 4096:
            raise DomainReceiptError("Domain-Deploymentnachweis hat ungültige Dateirechte")
        with os.fdopen(descriptor, "r") as stream:
            descriptor = None
            value = json.load(stream, object_pairs_hook=domain_object)
        if not isinstance(value, dict):
            raise ValueError("Kein Deploymentobjekt")
        observed = datetime.fromisoformat(value["observed_at"])
        digest = hashlib.sha256(domain_record_text(record).encode()).hexdigest()
        if (
            type(value.get("version")) is not int
            or value["version"] != 1
            or value.get("owner") != owner
            or type(value.get("generation")) is not int
            or value["generation"] != record["generation"]
            or value.get("record_sha256") != digest
            or value.get("hostname") != record["hostname"]
            or value.get("enabled") is not record["enabled"]
            or record.get("version") == 3
            and value.get("server_id") != record["server_id"]
            or value.get("status") not in {"APPLIED", "FAILED", "REMOVED"}
            or not re.fullmatch(r"[0-9a-f]{40}", value.get("applied_commit", ""))
            or not observed.tzinfo
            or not datetime.now(UTC) - timedelta(minutes=5) <= observed <= datetime.now(UTC) + timedelta(seconds=5)
        ):
            return None
        if value["status"] == "FAILED":
            raise DomainReceiptError("Domain-Controller konnte die gewünschte Route nicht übernehmen")
        return value if value["status"] == "APPLIED" else None
    except (ValueError, TypeError, KeyError):
        raise DomainReceiptError("Domain-Deploymentnachweis ist ungültig") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
