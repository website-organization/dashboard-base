import re
import subprocess
import sys
import tempfile
from pathlib import Path

repository = Path(sys.argv[1]).resolve()
commit = sys.argv[2]
if not re.fullmatch("[0-9a-f]{40}", commit):
    raise SystemExit("Vollständige Commit-SHA erforderlich")


def git(directory, *arguments, check=True):
    return subprocess.run(["git", "-C", str(directory), *arguments], check=check, text=True, capture_output=True)


origin = git(repository, "config", "--get", "remote.origin.url").stdout.strip().removesuffix(".git")
if origin not in {"https://github.com/website-organization/dashboard-devops", "git@github.com:website-organization/dashboard-devops"}:
    raise SystemExit("Nur das freigegebene dashboard-devops-Repository ist erlaubt")
for attempt in range(5):
    git(repository, "fetch", "--no-tags", "origin", "main")
    with tempfile.TemporaryDirectory(prefix="dashboard-release-") as location:
        worktree = Path(location)
        git(repository, "worktree", "add", "--detach", str(worktree), "FETCH_HEAD")
        try:
            manifest = worktree / "kustomization.yaml"
            original = manifest.read_text()
            updated, count = re.subn(r"(?m)^(    newTag: )sha-[0-9a-f]{40}$", lambda match: match[1] + "sha-" + commit, original)
            if count != 3:
                raise SystemExit("Genau drei bestehende versionierte Image-Tags erforderlich")
            if original == updated:
                print("Alle drei Image-Tags sind bereits aktuell.")
                raise SystemExit(0)
            manifest.write_text(updated)
            git(worktree, "add", "kustomization.yaml")
            git(
                worktree,
                "-c",
                "user.name=github-actions[bot]",
                "-c",
                "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                "commit",
                "-m",
                f"Deploy dashboard {commit}",
            )
            pushed = git(worktree, "push", "origin", "HEAD:main", check=False)
            if pushed.returncode == 0:
                print("Drei Image-Referenzen aktualisiert; ArgoCD übernimmt den Sync.")
                raise SystemExit(0)
            print(f"Deployment-Push fehlgeschlagen; erneuter Versuch {attempt + 1}/5.")
        finally:
            git(repository, "worktree", "remove", "--force", str(worktree))
raise SystemExit("DevOps-Push nach fünf Versuchen fehlgeschlagen")
