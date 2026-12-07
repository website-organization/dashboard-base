import hashlib
from pathlib import Path

from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.build_artifact_layout import build_artifact_directory

phase_rule_names = {
    0: "erfassung",
    5: "design",
    6: "mapping",
    9: "medienaufbereitung",
    2: "umsetzung",
    7: "technische-bereinigung",
    4: "pruefung",
}


def initialize_project_agents(build_id, refresh=False):
    root = build_artifact_directory(build_id).parent
    template = Path(__file__).with_name("website_rules")
    for path in sorted(template.rglob("*.md")):
        relative = path.relative_to(template)
        target = root / relative if relative.as_posix() == "AGENTS.md" else root / "regeln" / relative
        if refresh or not target.exists():
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            write_artifact_file(target, path.read_bytes())
        read_artifact_file(target)


def phase_rule_documents(phase, root=None):
    template = Path(__file__).with_name("website_rules")
    rules = Path(root) / "regeln" if root else template
    documents, visited, pending = [], set(), set()

    def load(name, path):
        if name in pending:
            raise ValueError("Zyklischer Regelverweis: " + name)
        if name in visited:
            return
        if path.is_symlink() or not path.is_file():
            raise ValueError("Verbindliche Regeldatei fehlt: " + name)
        pending.add(name)
        content = read_artifact_file(path) if root else path.read_bytes()
        text = content.decode("utf-8")
        documents.append({"path": name, "sha256": hashlib.sha256(content).hexdigest(), "content": text})
        for line in text.splitlines():
            if line.startswith("Regeldatei: "):
                relative = Path(line.removeprefix("Regeldatei: ").strip())
                if relative.is_absolute() or ".." in relative.parts or relative.parts[0] != "gemeinsame" or relative.suffix != ".md":
                    raise ValueError("Ungültiger gemeinsamer Regelverweis: " + str(relative))
                load("regeln/" + relative.as_posix(), rules / relative)
        pending.remove(name)
        visited.add(name)

    load("AGENTS.md", Path(root) / "AGENTS.md" if root else template / "AGENTS.md")
    name = phase_rule_names[phase] if isinstance(phase, int) else phase
    if name not in phase_rule_names.values():
        raise ValueError("Unbekannte Regelphase: " + str(name))
    load("regeln/" + name + "/AGENTS.md", rules / name / "AGENTS.md")
    return documents


def phase_agent_instructions(phase, root=None):
    return "\n\n".join(f"Regeldatei {entry['path']} · SHA256 {entry['sha256']}\n{entry['content']}" for entry in phase_rule_documents(phase, root))


def project_agent_instructions(workspace, phase=2):
    if workspace.directory.parent.name == "admin_aenderungen":
        from app.admin_change_rules import admin_phase_instructions

        return admin_phase_instructions(workspace.directory, phase)
    return phase_agent_instructions(phase, workspace.directory.parent)


def build_phase_instructions(phase, build_id):
    return phase_agent_instructions(phase, build_artifact_directory(build_id).parent)


def phase_rule_section(phase, name):
    phase_name = phase_rule_names[phase]
    content = Path(__file__).with_name("website_rules").joinpath(phase_name, "AGENTS.md").read_text()
    marker = "Abschnitt: " + name + "\n"
    if content.count(marker) != 1:
        raise ValueError("Regelabschnitt fehlt oder ist doppelt: " + name)
    return content.split(marker, 1)[1].split("\nAbschnitt-Ende", 1)[0].strip()
