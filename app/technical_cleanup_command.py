import json
import os
import subprocess
import sys
from pathlib import Path


def tool_commands(tool, files):
    typed = [name for name in files if name.endswith((".ts", ".tsx"))]
    html = [name for name in files if name.endswith(".html")]
    styled = [name for name in files if name.endswith((".html", ".css"))]
    formatted = [name for name in files if name.endswith((".html", ".css", ".ts", ".tsx", ".json"))]
    eslint = ["node_modules/.bin/eslint", "--max-warnings", "0", "--no-inline-config"]
    prettier = ["node_modules/.bin/prettier", "--config", ".prettierrc.json", "--no-editorconfig"]
    if tool == "lint":
        return (
            ([eslint + typed] if typed else [])
            + ([["node_modules/.bin/html-validate", "--max-warnings", "0", *html]] if html else [])
            + ([["just", "check-styles", *styled]] if styled else [])
        )
    if tool == "typescript":
        return [["just", "typecheck"]]
    if tool == "formatting":
        return [prettier + ["--check", *formatted]] if formatted else []
    if tool == "autofix":
        return ([eslint + ["--fix", *typed]] if typed else []) + ([prettier + ["--write", *formatted]] if formatted else [])
    raise ValueError("Unbekanntes technisches Prüfwerkzeug")


def execute_request(request):
    root = Path.cwd().resolve()
    site = root / request["site"]
    if site.parent != root / "all_websites" or site.is_symlink() or not site.is_dir():
        raise ValueError("Technische Prüfung benötigt die eigene reguläre Website")
    files = request["files"]
    if any(not isinstance(name, str) or not (root / name).resolve().is_relative_to(site) for name in files):
        raise ValueError("Technische Prüfung darf ausschließlich die eigene Website bearbeiten")
    results = []
    for arguments in tool_commands(request["tool"], files):
        process = subprocess.run(arguments, capture_output=True, text=True, errors="replace", check=False)
        results.append({"command": arguments, "returncode": process.returncode, "stdout": process.stdout, "stderr": process.stderr})
    return {"tool": request["tool"], "status": "PASSED" if all(result["returncode"] == 0 for result in results) else "FAILED", "results": results}


def main():
    path = Path(sys.argv[0] + ".json")
    result = execute_request(json.loads(path.read_text()))
    output = Path(str(path) + ".result")
    descriptor = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        json.dump(result, stream, ensure_ascii=False)


if __name__ == "__main__":
    main()
