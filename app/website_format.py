from pathlib import Path

from app.agent_files import AgentFileError, website_text
from app.runner_commands import RunnerCommandError, RunnerCommandTimeout, run_command
from app.website_validation import SiteValidationError, validation_feedback


def format_website(repository, workspace):
    before = workspace.files()
    names = [name for name in before if Path(name).suffix in {".html", ".ts", ".tsx"}]
    arguments = [f"all_websites/{repository.slug}/{name}" for name in names]
    passes = 1
    try:
        run_command(["just", "format-source", *arguments], repository.root, repository.environment)
        changed_names = [name for name in names if before[name] != (repository.site / name).read_bytes()]
        if changed_names:
            followup = [f"all_websites/{repository.slug}/{name}" for name in changed_names]
            run_command(["just", "format-source", *followup], repository.root, repository.environment)
            passes += 1
    except RunnerCommandTimeout:
        raise
    except RunnerCommandError as error:
        feedback = validation_feedback(error.diagnostics, repository.root, repository.slug, "format")
        if feedback["issues"]:
            raise SiteValidationError(feedback) from None
        raise
    replacements, issues = [], []
    for name in names:
        content = (repository.site / name).read_text(encoding="utf-8")
        try:
            website_text(content)
        except AgentFileError:
            issues.append({"path": name, "code": "file-limits", "line": 0, "column": 0})
        replacements.append({"path": name, "content": content})
    if issues:
        raise SiteValidationError({"step": "format", "issues": issues[:30]})
    try:
        workspace.apply({"files": replacements, "delete": []})
    except AgentFileError:
        raise SiteValidationError({"step": "format", "issues": [{"path": "index.html", "code": "change-limits", "line": 0, "column": 0}]}) from None
    repository.check_scope()
    changed = any(before[name] != (repository.site / name).read_bytes() for name in names)
    return {"tool": "root-prettier", "changed": changed, "files": names, "passes": passes}
