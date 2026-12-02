import hashlib
import shlex
from difflib import unified_diff


def tool_diagnostics(result):
    lines = []
    for entry in result["results"]:
        if "command" in entry:
            lines.extend(["$ " + shlex.join(entry["command"]), "Exitcode: " + str(entry["returncode"])])
            lines.extend(value for value in (entry.get("stdout"), entry.get("stderr")) if value)
        else:
            lines.append(entry["path"] + ": " + entry["message"])
            if entry.get("actual"):
                lines.append("Erfasst: " + str(entry["actual"]) + "; maximal 150 Zeilen und 150 Zeichen pro Zeile.")
    return "\n".join(lines) or "Keine Befunde."


def changed_sources(before, after):
    result = []
    for path in sorted(before.keys() | after.keys()):
        if before.get(path) == after.get(path):
            continue
        old, new = before.get(path, b""), after.get(path, b"")
        result.append(
            {
                "path": path,
                "before": hashlib.sha256(old).hexdigest() if path in before else None,
                "after": hashlib.sha256(new).hexdigest() if path in after else None,
                "diff": "".join(
                    unified_diff(old.decode("utf-8").splitlines(True), new.decode("utf-8").splitlines(True), fromfile=path, tofile=path)
                ),
            }
        )
    return result
