import subprocess
from pathlib import Path


def run(*arguments):
    subprocess.run(arguments, check=True)


def git_files(*arguments):
    result = subprocess.run(["git", *arguments], check=True, capture_output=True)
    return set(result.stdout.decode().strip("\0").split("\0")) - {""}


def main():
    files = git_files("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    existing = [Path(name) for name in sorted(files) if Path(name).is_file()]
    for path in existing:
        if path.suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".woff2", ".mp4"}:
            continue
        lines = path.read_text().splitlines()
        if len(lines) > 150 or any(len(line) > 150 for line in lines):
            raise SystemExit(f"Dateigrenze verletzt: {path}")
        if path.suffix in {".js", ".jsx"}:
            raise SystemExit(f"TypeScript erforderlich: {path}")
    changed = git_files("ls-files", "-z", "--others", "--exclude-standard")
    has_commit = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], capture_output=True).returncode == 0
    if has_commit:
        changed |= git_files("diff", "HEAD", "--name-only", "-z", "--diff-filter=ACMR")
    else:
        changed |= files
    changed_paths = [name for name in sorted(changed) if Path(name).is_file()]
    python_files = [name for name in changed_paths if name.endswith(".py")]
    typescript_files = [name for name in changed_paths if name.endswith((".ts", ".tsx"))]
    html_files = [name for name in changed_paths if name.endswith(".html")]
    if python_files:
        run(".venv/bin/ruff", "check", *python_files)
        run(".venv/bin/ruff", "format", "--check", *python_files)
    if typescript_files:
        run("node_modules/.bin/eslint", "--max-warnings", "0", *typescript_files)
        run("node_modules/.bin/tsc", "--noEmit")
    if html_files:
        run("node_modules/.bin/html-validate", *html_files)
    if typescript_files or html_files:
        run("node_modules/.bin/prettier", "--check", *typescript_files, *html_files)


if __name__ == "__main__":
    main()
