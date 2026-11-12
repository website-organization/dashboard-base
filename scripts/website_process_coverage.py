import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname


def collect_website_process_coverage(checks, directory):
    prefixes = ("integration.website_selection_", "integration.website_sequence_", "integration.website_build_", "integration.website_guard_")
    selected = [check["id"] for check in checks if check["id"].startswith(prefixes)]
    if not selected:
        return {"status": "NOT_EXECUTED", "contexts": []}
    native = directory / "website-v8"
    normalized = directory / "website-v8-normalized"
    shutil.rmtree(normalized, ignore_errors=True)
    normalized.mkdir()
    contexts = []
    for identifier in selected:
        source = native / hashlib.sha256(identifier.encode()).hexdigest()
        paths = list(source.glob("coverage-*.json"))
        if not paths or (source / "context.txt").read_text() != identifier:
            raise RuntimeError("Nativer Website-Prozessnachweis fehlt: " + identifier)
        for path in paths:
            value = json.loads(path.read_text())
            for entry in value.get("source-map-cache", {}).values():
                mapping = entry.get("data")
                if mapping:
                    mapping["sources"] = [url2pathname(urlsplit(name).path) if name.startswith("file://") else name for name in mapping["sources"]]
            (normalized / path.name).write_text(json.dumps(value))
        contexts.append({"id": identifier, "native_directory": str(source), "process_files": len(paths)})
    destination = directory / "website-javascript"
    subprocess.run(
        [
            "node_modules/.bin/c8",
            "report",
            "--src=.test-assets/websites/scripts",
            "--include=.test-assets/websites/scripts/**/*.ts",
            "--temp-directory=" + str(normalized),
            "--reports-dir=" + str(destination),
        ],
        check=True,
    )
    coverage = json.loads((destination / "coverage-final.json").read_text())
    root = Path(".test-assets/websites/scripts").resolve()
    if not coverage or any(root not in Path(name).parents for name in coverage):
        raise RuntimeError("Website-Prozessabdeckung enthält keine eindeutigen eigenen Quellen")
    return {
        "status": "PASSED",
        "classification": "NATIVE_V8_FROM_REAL_NODE_AND_GIT_PROCESSES",
        "contexts": contexts,
        "summary": json.loads((destination / "coverage-summary.json").read_text())["total"],
        "report": str(destination / "coverage-final.json"),
        "limitations": [
            "Native files retain each test context; the combined Istanbul report has no per-test contexts.",
            "Unloaded source files have synthetic zero entries; actual function counts require the separate inventory.",
        ],
    }
