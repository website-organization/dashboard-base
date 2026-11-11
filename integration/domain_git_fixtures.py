import json
from types import SimpleNamespace

from app.domain_repository import DomainRepository
from app.domain_requests import domain_owner
from app.runner_commands import command_environment, run_command


def local_domain_repository(case, selected):
    home = case.directory / "own-git-home"
    home.mkdir(mode=0o700)
    environment = command_environment(home)

    def git(directory, *arguments):
        return run_command(["git", "-c", "core.hooksPath=/dev/null", *arguments], directory, environment).strip()

    remote, seed, checkout = [case.directory / name for name in ["own-domain-remote.git", "own-domain-seed", "own-domain-checkout"]]
    seed.mkdir(mode=0o700)
    git(case.directory, "init", "--bare", "--initial-branch=main", str(remote))
    git(seed, "init", "--initial-branch=main")
    foreign = "customer-domains/" + "f" * 64 + ".json"
    for name, content in [(foreign, '{"foreign":"Own unrelated fixture must remain"}'), ("shared/keep.txt", "Own shared fixture must remain")]:
        path = seed / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(seed, "add", ".")
    git(seed, "commit", "--quiet", "-m", "Own isolated domain fixture")
    git(seed, "remote", "add", "origin", str(remote))
    git(seed, "push", "--quiet", "origin", "main")
    git(case.directory, "clone", "--quiet", str(remote), str(checkout))
    owner = domain_owner(selected.customer.id)
    case.assertNotEqual(owner, "f" * 64)
    case.assertTrue(remote.is_relative_to(case.directory))
    return SimpleNamespace(
        repository=DomainRepository(checkout, environment),
        remote=remote,
        seed=seed,
        git=git,
        owner=owner,
        filename=f"customer-domains/{owner}.json",
        foreign=foreign,
        before=git(remote, "rev-parse", "main"),
    )


def commit_domain_fixture(fixture, content):
    target = fixture.seed / fixture.filename
    target.write_text(json.dumps(content) if not isinstance(content, str) else content)
    fixture.git(fixture.seed, "add", "--", fixture.filename)
    fixture.git(fixture.seed, "commit", "--quiet", "-m", "Own preexisting domain fixture")
    fixture.git(fixture.seed, "push", "--quiet", "origin", "main")
    return fixture.git(fixture.remote, "rev-parse", "main")
