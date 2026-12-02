import hashlib

from app.acceptance_code_dependencies import acceptance_code_dependencies
from app.browser_program import browser_program_identity


def acceptance_tools(repository, name=None):
    names = (
        "package.json",
        "package-lock.json",
        "justfile",
        "pyproject.toml",
        "tsconfig.json",
        "eslint.config.ts",
        ".prettierrc.json",
        ".htmlvalidate.json",
    )
    paths = [repository.root / name for name in names]
    if name is None or name in {"formatting", "lint", "technical_cleanup"}:
        paths.extend(path for folder in ("scripts", "shared") for path in (repository.root / folder).rglob("*") if path.is_file())
    records = {str(path.relative_to(repository.root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths if path.is_file()}
    records.update({"acceptance/" + path: digest for path, digest in acceptance_code_dependencies(name).items()})
    if name is None:
        records["browser_program"] = browser_program_identity()
    return records
