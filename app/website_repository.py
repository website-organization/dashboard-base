import hashlib
import shlex
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError, website_slug
from app.git_authentication import https_git_environment
from app.runner_commands import RunnerCommandError, RunnerCommandTimeout, command_environment, run_command
from app.website_validation import SiteValidationError, validation_feedback


class WebsiteRepository:
    def __init__(self, directory, slug, environment, git_environment=None):
        self.root = Path(directory)
        self.slug = website_slug(slug)
        self.site = self.root / "all_websites" / self.slug
        self.environment = environment
        self.git_environment = git_environment or environment
        self.prepared_dependencies = None
        self.validated_release = None

    def git(self, *arguments):
        timeout = 60 if arguments and arguments[0] == "push" else 120
        return run_command(["git", "-c", "core.hooksPath=/dev/null", *arguments], self.root, self.git_environment, timeout=timeout).strip()

    def check_scope(self):
        changed = self.git("diff", "HEAD", "--name-only", "-z").split("\0")
        changed += self.git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
        if any(name and not name.startswith(f"all_websites/{self.slug}/") for name in changed):
            raise AgentFileError("Runner hat Dateien außerhalb der zugeordneten Website verändert")

    def check_command(self, step, arguments, environment=None):
        try:
            run_command(arguments, self.root, environment or self.environment)
        except RunnerCommandTimeout:
            raise
        except RunnerCommandError as error:
            feedback = validation_feedback(error.diagnostics, self.root, self.slug, step)
            if feedback["issues"]:
                raise SiteValidationError(feedback) from None
            raise

    def check_lint(self, base=None):
        environment = dict(self.environment, LINT_BASE_SHA=base) if base else self.environment
        self.check_command("lint", ["just", "lint-changed"], environment)
        self.check_scope()
        return {"lint": "PASSED", "selective_build": "PENDING", "browser": "PENDING"}

    def check_build(self, base=None):
        self.check_lint(base)
        self.check_command("build", ["just", "build-site", self.slug])
        self.check_scope()
        entry = self.root / "dist" / self.slug / "index.html"
        if not entry.is_file() or entry.is_symlink() or not entry.stat().st_size:
            raise AgentFileError("Selektiver Website-Build ohne Einstiegsseite")
        return {"lint": "PASSED", "selective_build": "PASSED", "browser": "PENDING"}

    def prepare(self):
        self.check_scope()
        fingerprint = hashlib.sha256(b"\0".join((self.root / name).read_bytes() for name in ("package.json", "justfile"))).hexdigest()
        if fingerprint != self.prepared_dependencies or not (self.root / "node_modules").is_dir() or not (self.root / ".venv/bin/ruff").is_file():
            run_command(["just", "setup"], self.root, self.environment, timeout=300)
            self.prepared_dependencies = fingerprint
        self.check_scope()

    def receive(self, workspace):
        if workspace.slug != self.slug or self.site.is_symlink() or (self.root / "all_websites").is_symlink():
            raise AgentFileError("Nur die zugeordnete Website darf übernommen werden")
        workspace.inventory()
        if self.site.exists():
            shutil.rmtree(self.site)
        shutil.copytree(workspace.site, self.site)
        self.check_scope()


@contextmanager
def website_repository(slug, repository, directory=None, ssh_identity=None, known_hosts=None, credential_file=None):
    website_slug(slug)
    with TemporaryDirectory(prefix="website-repository-", dir=directory) as temporary:
        location = Path(temporary)
        home = location / "home"
        home.mkdir(mode=0o700)
        environment = command_environment(home)
        if credential_file and (ssh_identity or known_hosts):
            raise ValueError("Nur eine Git-Anmeldemethode konfigurieren")
        if bool(ssh_identity) != bool(known_hosts):
            raise ValueError("Git-SSH-Schlüssel und bekannte Hostschlüssel gemeinsam konfigurieren")
        if ssh_identity:
            identity, hosts = location / "git-identity", location / "git-hosts"
            for source, target in [(ssh_identity, identity), (known_hosts, hosts)]:
                target.write_bytes(Path(source).read_bytes())
                target.chmod(0o600)
            options = ["ssh", "-F", "/dev/null", "-i", str(identity), "-o", f"UserKnownHostsFile={hosts}"]
            options += ["-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ConnectTimeout=20"]
            environment["GIT_SSH_COMMAND"] = shlex.join(options)
        git_environment = https_git_environment(environment, str(repository), credential_file) if credential_file else environment
        checkout = location / "checkout"
        arguments = ["git", "clone", "--quiet", "--sparse", "--filter=blob:none", "--single-branch", "--branch", "main", "--", str(repository)]
        run_command([*arguments, str(checkout)], location, git_environment)
        workspace = WebsiteRepository(checkout, slug, environment, git_environment)
        workspace.git("sparse-checkout", "init", "--cone")
        workspace.git("sparse-checkout", "set", "--", "scripts", "shared", f"all_websites/{slug}")
        if (checkout / "all_websites").is_symlink() or workspace.site.is_symlink():
            raise AgentFileError("Website-Verzeichnis darf kein Symlink sein")
        yield workspace
