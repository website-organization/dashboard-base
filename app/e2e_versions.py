import re

from flask import current_app


def valid_release(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{40}|local", value))


def backend_versions(previous):
    if not isinstance(previous, list) or any(not valid_release(value) for value in previous) or len(previous) != len(set(previous)):
        raise ValueError("Gespeicherte Backend-Versionen sind ungültig")
    release = current_app.config.get("DASHBOARD_RELEASE")
    return [*previous, release] if valid_release(release) and release not in previous else list(previous)


def validate_browser_versions(value):
    if not isinstance(value, list) or len(value) > 32:
        raise ValueError("Begrenzte Softwareversionsliste erforderlich")
    found = set()
    for entry in value:
        if not isinstance(entry, dict) or set(entry) != {"component", "release"}:
            raise ValueError("Vollständiger Softwareversionsnachweis erforderlich")
        component, release = entry["component"], entry["release"]
        if not isinstance(component, str) or component not in {"browser", "admin", "freelancer", "portal"} or not valid_release(release):
            raise ValueError("Ungültige Browser-Softwareversion")
        pair = (component, release)
        if pair in found:
            raise ValueError("Doppelte Browser-Softwareversion")
        found.add(pair)
    return value


def recorded_versions(backend, browser):
    result = []
    for release in backend if isinstance(backend, list) else []:
        if valid_release(release) and {"component": "backend", "release": release} not in result:
            result.append({"component": "backend", "release": release})
    for versions in browser:
        try:
            entries = validate_browser_versions(versions)
        except ValueError:
            continue
        for entry in entries:
            if entry not in result:
                result.append(entry)
    return result
