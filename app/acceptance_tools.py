from pathlib import Path
import hashlib

from app.browser_program import browser_program_identity


def acceptance_tools(repository):
    names = ("package.json", "package-lock.json", "justfile", "pyproject.toml", "tsconfig.json")
    paths = [repository.root / name for name in names]
    paths.extend(path for folder in ("scripts", "shared") for path in (repository.root / folder).rglob("*") if path.is_file())
    records = {str(path.relative_to(repository.root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths if path.is_file()}
    program = Path(__file__).parent
    records["acceptance_program"] = hashlib.sha256(b"".join(path.read_bytes() for path in sorted(program.rglob("*.py")))).hexdigest()
    records["browser_program"] = browser_program_identity()
    return records
