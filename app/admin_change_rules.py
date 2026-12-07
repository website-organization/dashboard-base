from pathlib import Path

from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.website_project_results import project_phase_directory


def initialize_admin_rules(directory, instruction, policy=7):
    template = Path(__file__).with_name("admin_change_rules")
    write_artifact_file(directory / "anweisung.txt", instruction.encode())
    rules = directory / "regeln"
    rules.mkdir(mode=0o700, exist_ok=True)
    write_artifact_file(rules / "phasenuebergreifend.md", (template / "phasenuebergreifend.md").read_bytes())
    common = Path(__file__).with_name("website_rules") / "gemeinsame"
    for name in ("ladeverhalten", "google-maps", "panorama"):
        write_artifact_file(rules / f"{name}.md", (common / f"{name}.md").read_bytes())
    phases = {0: "planung", 2: "umsetzung", 7: "technische_bereinigung", 4: "pruefung"}
    if policy == 8:
        phases.update({5: "design", 0: "planung_mit_design", 9: "medienaufbereitung", 2: "umsetzung_mit_medien"})
    for phase, name in phases.items():
        target = project_phase_directory(directory, 1, phase, policy) / "AGENTS.md"
        write_artifact_file(target, (template / f"{name}.md").read_bytes())


def admin_phase_instructions(directory, phase):
    root = directory.resolve()
    visited, documents = set(), []

    def load(path):
        path = path.resolve()
        if not path.is_relative_to(root):
            raise ValueError("Regelverweis verlässt den Änderungsauftrag")
        if path in visited:
            return
        visited.add(path)
        content = read_artifact_file(path).decode()
        documents.append(f"Regeldatei {path.relative_to(root)}\n{content}")
        for line in content.splitlines():
            if line.startswith("Regeldatei: "):
                load(path.parent / line.removeprefix("Regeldatei: ").strip())

    load(project_phase_directory(directory, 1, phase) / "AGENTS.md")
    return "\n\n".join(documents)
