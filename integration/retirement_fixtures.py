from types import SimpleNamespace

from app.database import database
from app.models import Job
from app.queue import claim
from app.runner_commands import command_environment, run_command
from integration.preview_fixtures import ready_preview


def cleanup_request(case):
    preview = ready_preview(case)
    body = {"commit": preview.publication["commit"], "sequence": preview.publication["sequence"], "confirmed": True}
    response = preview.admin_client.post(
        "/api/websites/" + preview.customer.slug + "/preview/delete",
        json=body,
        headers={"X-CSRF-Token": preview.admin_csrf},
    )
    case.assertEqual(response.status_code, 202, response.json)
    job = database.session.get(Job, response.json["id"])
    case.assertEqual(job.kind, "DEMO_CLEANUP")
    return preview, job, body


def claimed_cleanup(case):
    preview, job, body = cleanup_request(case)
    identifier = job.id
    envelope = claim()
    case.assertEqual((envelope["id"], envelope["kind"]), (identifier, "DEMO_CLEANUP"))
    payload = dict(database.session.get(Job, identifier).payload)
    return SimpleNamespace(preview=preview, job_id=identifier, envelope=envelope, payload=payload, body=body)


def local_source_repository(case, slug):
    home = case.directory / "git-home"
    home.mkdir(mode=0o700)
    environment = command_environment(home)

    def git(directory, *arguments):
        return run_command(["git", "-c", "core.hooksPath=/dev/null", *arguments], directory, environment).strip()

    remote, seed = case.directory / "own-remote.git", case.directory / "own-seed"
    seed.mkdir(mode=0o700)
    git(case.directory, "init", "--bare", "--initial-branch=main", str(remote))
    git(seed, "init", "--initial-branch=main")
    for name, content in [
        (f"all_websites/{slug}/index.html", "Own source"),
        ("all_websites/own-unrelated/index.html", "Foreign fixture must remain"),
        ("shared/keep.txt", "Shared fixture must remain"),
    ]:
        path = seed / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(seed, "add", ".")
    git(seed, "commit", "--quiet", "-m", "Own isolated fixture")
    git(seed, "remote", "add", "origin", str(remote))
    git(seed, "push", "--quiet", "origin", "main")
    case.application.config.update(
        WEBSITE_RUNNER_DIRECTORY=str(case.directory / "runner"),
        WEBSITE_REPOSITORY_URL=str(remote),
        WEBSITE_GIT_KEY_FILE=None,
        WEBSITE_GIT_HOSTS_FILE=None,
        WEBSITE_GIT_CREDENTIAL_FILE=None,
    )
    case.assertTrue(remote.is_relative_to(case.directory))
    return SimpleNamespace(remote=remote, git=git, before=git(remote, "rev-parse", "main"))
