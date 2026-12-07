import os
import re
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
    base = os.environ.get("LINT_BASE_SHA")
    if base:
        if not re.fullmatch("[0-9a-f]{40}", base):
            raise SystemExit("LINT_BASE_SHA muss eine Commit-SHA sein")
        changed |= files if set(base) == {"0"} else git_files("diff", base, "HEAD", "--name-only", "-z", "--diff-filter=ACMR")
    if changed & {"pyproject.toml", "requirements.txt"}:
        changed |= {name for name in files if name.endswith(".py")}
    if changed & {"tsconfig.json", "eslint.config.ts", "package.json", ".prettierrc.json"}:
        changed |= {name for name in files if name.endswith((".ts", ".tsx"))}
    if changed & {".htmlvalidate.json", ".prettierrc.json"}:
        changed |= {name for name in files if name.endswith(".html")}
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
    template_html = [name for name in html_files if name.startswith("app/website_template/")]
    normal_html = [name for name in html_files if name not in template_html]
    if normal_html:
        run("node_modules/.bin/html-validate", *normal_html)
    if template_html:
        run("node", "--import", "tsx", "scripts/check_website_html.ts", *template_html)
    if typescript_files or html_files:
        run("node_modules/.bin/prettier", "--check", *typescript_files, *html_files)


if __name__ == "__main__":
    main()
