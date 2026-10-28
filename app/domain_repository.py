import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import current_app

from app.domain_names import domain_hostname
from app.domain_requests import domain_object, domain_record_text
from app.git_authentication import https_git_environment
from app.job_action_required import JobActionRequired
from app.runner_commands import RunnerCommandError, command_environment, run_command


class DomainRepositoryConflict(JobActionRequired):
    pass


class DomainRepository:
    def __init__(self, root, environment):
        self.root, self.environment = Path(root), environment

    def git(self, *arguments):
        return run_command(["git", "-c", "core.hooksPath=/dev/null", *arguments], self.root, self.environment, timeout=60).strip()

    def write(self, owner, record, before_push):
        try:
            valid_hostname = isinstance(record, dict) and domain_hostname(record.get("hostname")) == record.get("hostname")
        except ValueError:
            valid_hostname = False
        if (
            not isinstance(owner, str)
            or not re.fullmatch(r"[0-9a-f]{64}", owner)
            or not valid_hostname
            or set(record) != {"version", "generation", "hostname", "enabled"}
            or type(record["version"]) is not int
            or record["version"] != 1
            or type(record["generation"]) is not int
            or not 1 <= record["generation"] <= 9223372036854775807
            or type(record["enabled"]) is not bool
        ):
            raise DomainRepositoryConflict("Domainvorgabe benötigt einen eindeutigen Eigentümer und Hostnamen")
        filename = f"customer-domains/{owner}.json"
        for _ in range(3):
            self.git("fetch", "--quiet", "origin", "main")
            self.git("reset", "--hard", "origin/main")
            target = self.root / filename
            if (self.root / "customer-domains").is_symlink() or target.is_symlink():
                raise DomainRepositoryConflict("Domainregister enthält eine Verknüpfung")
            if target.exists():
                if not target.is_file() or target.stat().st_size > 4096:
                    raise DomainRepositoryConflict("Vorhandene Domainvorgabe ist ungültig")
                try:
                    previous = json.loads(target.read_text(), object_pairs_hook=domain_object)
                    valid = (
                        isinstance(previous, dict)
                        and set(previous) == {"version", "generation", "hostname", "enabled"}
                        and type(previous["version"]) is int
                        and previous["version"] == 1
                        and type(previous["generation"]) is int
                        and 1 <= previous["generation"] <= 9223372036854775807
                        and type(previous["enabled"]) is bool
                        and domain_hostname(previous["hostname"]) == previous["hostname"]
                    )
                except (ValueError, UnicodeError):
                    valid = False
                if not valid or previous["generation"] > record["generation"]:
                    raise DomainRepositoryConflict("Domainregister widerspricht der aktuellen Vorgabe")
                if previous["generation"] == record["generation"]:
                    if previous != record:
                        raise DomainRepositoryConflict("Domain-Generation wurde mit anderem Inhalt bereits verwendet")
                    with before_push():
                        return self.git("log", "-1", "--format=%H", "--", filename)
            target.parent.mkdir(mode=0o700, exist_ok=True)
            target.write_text(domain_record_text(record) + "\n")
            self.git("add", "--", filename)
            changed = [name for name in self.git("diff", "--cached", "--name-only", "-z").split("\0") if name]
            if changed != [filename]:
                raise DomainRepositoryConflict("Domain-Commit würde fremde Dateien verändern")
            self.git("commit", "--quiet", "-m", f"Update customer domain route\n\nDomain-Route: {owner}:{record['generation']}")
            commit = self.git("rev-parse", "HEAD")
            try:
                with before_push():
                    self.git("push", "--quiet", "origin", "HEAD:refs/heads/main")
                return commit
            except RunnerCommandError:
                continue
        self.git("fetch", "--quiet", "origin", "main")
        value = self.git("show", "origin/main:" + filename)
        if value == domain_record_text(record):
            with before_push():
                return self.git("log", "origin/main", "-1", "--format=%H", "--", filename)
        raise RunnerCommandError("Domain-Push nach begrenzten Wiederholungen fehlgeschlagen")


@contextmanager
def domain_repository():
    repository = current_app.config["WEBSITE_DEVOPS_REPOSITORY_URL"]
    if repository != "https://github.com/website-organization/bievjucs-websites-devops.git":
        raise DomainRepositoryConflict("Nur das Website-DevOps-Repository darf Domainvorgaben erhalten")
    credentials = current_app.config.get("WEBSITE_GIT_CREDENTIAL_FILE")
    if not credentials:
        raise DomainRepositoryConflict("Git-Zugang für Domainvorgaben fehlt")
    with TemporaryDirectory(prefix="domain-repository-") as temporary:
        root = Path(temporary)
        home = root / "home"
        home.mkdir(mode=0o700)
        environment = https_git_environment(command_environment(home), repository, credentials)
        checkout = root / "checkout"
        run_command(
            ["git", "clone", "--quiet", "--no-checkout", "--filter=blob:none", "--single-branch", "--branch", "main", repository, str(checkout)],
            root,
            environment,
            timeout=60,
        )
        result = DomainRepository(checkout, environment)
        result.git("sparse-checkout", "init", "--cone")
        result.git("sparse-checkout", "set", "--", "customer-domains")
        result.git("checkout", "--quiet", "main")
        yield result
