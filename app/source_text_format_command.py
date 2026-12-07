import json
import subprocess
import sys
from pathlib import Path, PurePosixPath


def allowed_project_file(name):
    if not isinstance(name, str):
        return False
    path = PurePosixPath(name)
    return (
        not path.is_absolute()
        and ".." not in path.parts
        and not name.startswith(("-", "scripts/", "node_modules/"))
        and path.suffix in {".html", ".css", ".ts", ".tsx", ".json"}
    )


if __name__ == "__main__":
    files = json.loads(Path(sys.argv[0] + ".json").read_text())
    if not isinstance(files, list) or not files or not all(allowed_project_file(name) for name in files):
        raise ValueError("Projektformatierung benötigt eigene Website-Quelldateien")
    for start in range(0, len(files), 128):
        subprocess.run(
            ["node_modules/.bin/prettier", "--config", ".prettierrc.json", "--no-editorconfig", "--write", *files[start : start + 128]],
            check=True,
        )
