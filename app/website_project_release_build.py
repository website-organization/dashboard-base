import json
import shutil

from app.agent_files import website_path
from app.runner_commands import run_command
from app.website_project_files import validate_project_imports
from app.website_project_template import check_project_configuration


def build_project_release(repository, identity, environment):
    root = repository.site
    check_project_configuration(root)
    validate_project_imports(root)
    run_command(["just", "setup"], root, environment, 300)
    base = f"/_releases/{identity['sequence']:012d}-{identity['commit']}/"
    run_command(["just", "build"], root, {**environment, "WEBSITE_RELEASE_BASE": base}, 300)
    check_project_configuration(root)
    validate_project_imports(root)
    destination = repository.root / "dist" / repository.slug
    shutil.copytree(root / "dist", destination)
    index = destination / "index.html"
    for metadata in sorted((root / "src/routes").glob("*.json")):
        for route in json.loads(metadata.read_text()):
            path = website_path(route["path"].removeprefix("/"))
            if not path.endswith(".html"):
                raise ValueError("SPA-Seiten benötigen einen eigenen gültigen HTML-Seitenpfad")
            target = destination / path
            if target == index:
                continue
            if target.exists():
                raise ValueError("SPA-Seitenpfad überschreibt ein vorhandenes Veröffentlichungsartefakt")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(index, target)
    (destination / ".website-release.json").write_text(json.dumps(identity, sort_keys=True))
