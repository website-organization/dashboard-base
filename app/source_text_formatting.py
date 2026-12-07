import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError
from app.build_artifact_files import write_artifact_file
from app.runner_commands import command_environment, run_command


def format_project_texts(workspace, files):
    format_project_files(workspace, files)
    for name, entry in files.items():
        if json.loads((workspace.site / name).read_text()) != json.loads(entry["content"]):
            raise AgentFileError("Formatierung hat einen Originaltext verändert", name)


def format_project_files(workspace, files):
    names = sorted(name for name in files if Path(name).suffix in {".html", ".css", ".ts", ".tsx", ".json"})
    if not names:
        return
    with TemporaryDirectory(prefix="project-source-format-", dir=workspace.root) as temporary:
        script = Path(temporary) / "format.py"
        write_artifact_file(script, Path(__file__).with_name("source_text_format_command.py").read_bytes())
        write_artifact_file(Path(str(script) + ".json"), json.dumps(names).encode())
        run_command(["just", "manual-python", str(script)], workspace.site, command_environment(workspace.site), 300)
