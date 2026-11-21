import hashlib
import json
import os
import re
import stat


def function_payload_bytes(content):
    encoded = json.dumps(content, ensure_ascii=True, sort_keys=True, allow_nan=False).encode()
    if not 0 < len(encoded) <= 1048576:
        raise ValueError("Originalfunktions-Prüfprogramm überschreitet seine Dateigrenze")
    return encoded


def resumed_function_payload(payload, expected_sha256):
    if hashlib.sha256(function_payload_bytes(payload)).hexdigest() == expected_sha256:
        return payload
    information = payload["information"]
    if any("viewport_limits" in entry for entry in information["media"]):
        media = [{key: value for key, value in entry.items() if key != "viewport_limits"} for entry in information["media"]]
        previous = {**payload, "information": {**information, "media": media}}
        if hashlib.sha256(function_payload_bytes(previous)).hexdigest() == expected_sha256:
            return previous
    raise ValueError("Originalfunktions-Prüfprogramm wurde seit seiner Beauftragung geändert")


def read_owned_function_payload(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o640:
            raise ValueError("Originalfunktions-Prüfprogramm benötigt eine geschützte eigene reguläre Datei")
        if not 0 < attributes.st_size <= 1048576:
            raise ValueError("Originalfunktions-Prüfprogramm überschreitet seine Dateigrenze")
        content = source.read(1048577)
        if len(content) != attributes.st_size:
            raise ValueError("Originalfunktions-Prüfprogramm wurde beim Lesen verändert")
        return content


def publish_function_payload(directory, identifier, content):
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise ValueError("Eindeutige eigene Funktionsauftragskennung erforderlich")
    if directory.is_symlink() or not directory.is_dir() or directory.stat().st_mode & 0o007:
        raise ValueError("Geschütztes Originalfunktions-Prüfverzeichnis fehlt")
    encoded = function_payload_bytes(content)
    target, temporary = directory / (identifier + ".functions"), directory / (identifier + ".functions.pending")
    if target.is_symlink():
        raise ValueError("Originalfunktions-Prüfprogramm darf keine Verknüpfung sein")
    if target.exists():
        if read_owned_function_payload(target) != encoded:
            raise ValueError("Gespeichertes Originalfunktions-Prüfprogramm wurde verändert")
        return hashlib.sha256(encoded).hexdigest()
    if temporary.is_symlink():
        raise ValueError("Temporäres Originalfunktions-Prüfprogramm darf keine Verknüpfung sein")
    if temporary.exists():
        if not temporary.is_file() or temporary.stat().st_uid != os.geteuid():
            raise ValueError("Fremdes temporäres Originalfunktions-Prüfprogramm")
        temporary.unlink()
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    with os.fdopen(descriptor, "wb") as output:
        os.fchmod(output.fileno(), 0o640)
        output.write(encoded)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, target)
    return hashlib.sha256(encoded).hexdigest()
