import re
from pathlib import Path

from app.browser_program import browser_program_identity
from app.source_function_inventory import inventory_digest


def interaction_program_sha256():
    records = browser_program_identity()
    root = Path(__file__).parent
    browser = root.parent / "browser"
    pending = [browser / "original-audit.ts", browser / "update-reference.ts"]
    selected, visited = {}, set()
    while pending:
        path = pending.pop()
        if path in visited:
            continue
        visited.add(path)
        if not path.is_file() or not path.is_relative_to(browser):
            return inventory_digest(records)
        relative = path.relative_to(browser)
        for name in ("browser/" + relative.as_posix(), "dist/mock-browser/browser/" + relative.with_suffix(".js").as_posix()):
            if name in records:
                selected[name] = records[name]
        source = path.read_text()
        if re.search(r"import\(\s*[^\s\"']", source):
            return inventory_digest(records)
        imports = re.findall(r"(?:from\s+|import\s*\()?[\"'](\./[^\"']+)[\"']", source)
        pending.extend((path.parent / address).with_suffix(".ts").resolve() for address in imports)
    selected.update({name: digest for name, digest in records.items() if "playwright" in name or name in {"package.json", "package-lock.json"}})
    names = (
        "source_interaction_observations.py",
        "source_intent_observations.py",
        "source_interaction_resume.py",
        "source_audit_receipt.py",
        "source_audit_storage.py",
        "update_interaction_capture.py",
        "update_reference_capture.py",
    )
    for name in names:
        selected["app/" + name] = inventory_digest((root / name).read_text())
    return inventory_digest(selected)
