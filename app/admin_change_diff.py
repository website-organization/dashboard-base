from app.admin_change_identity import lead_directory
from app.website_phase_git import phase_git_repository
from app.website_project_files import project_configuration


def admin_change_diff(progress, workspace):
    git = progress.state["lead_git"]
    prefix = workspace.site.relative_to(lead_directory(workspace.directory)).as_posix() + "/"
    with phase_git_repository(progress).locked() as repository:
        first = "1:9" if progress.state["pipeline"]["policy"] == 8 else "1:2"
        before, after = git["before"][first], git["after"].get("1:7", git["after"]["1:2"])
        names = repository.command("diff", "--name-only", "--no-renames", "-z", before, after, "--", prefix)
        files = [name.removeprefix(prefix) for name in names.split("\0") if name]
        files = [name for name in files if name not in project_configuration and not name.startswith("scripts/")]
        patch = (
            repository.command("diff", "--no-ext-diff", "--no-renames", "--unified=3", before, after, "--", *(prefix + name for name in files))
            if files
            else ""
        )
    return {"before": before, "after": after, "files": files, "patch": patch}
