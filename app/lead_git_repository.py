import fcntl
import json
import os
import re
from contextlib import contextmanager

from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file
from app.build_artifact_layout import private_artifact_directory
from app.runner_commands import command_environment, run_command


class LeadGitRepository:
    def __init__(self, directory):
        self.root = private_artifact_directory(directory)
        self.environment = command_environment(self.root)
        self.active = False
        self.descriptor = None

    def command(self, *arguments):
        try:
            return run_command(
                ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "-c", "gc.auto=0", *arguments],
                self.root,
                self.environment,
                600,
                pass_fds=(self.descriptor,) if self.descriptor is not None else (),
            ).strip()
        except BaseException:
            if self.active:
                self.clear_locks()
            raise

    def clear_locks(self):
        for path in (self.root / ".git").rglob("*.lock"):
            if path.name != "phase-checkpoints.lock" and not path.is_symlink() and path.is_file() and path.stat().st_uid == os.geteuid():
                path.unlink(missing_ok=True)

    @contextmanager
    def locked(self):
        metadata = self.root / ".git"
        if not metadata.exists() and not metadata.is_symlink():
            self.command("init", "--quiet", "--initial-branch=main", "--object-format=sha1", ".")
        if metadata.is_symlink() or not metadata.is_dir() or metadata.resolve() != metadata:
            raise ValueError("Lead-Git benötigt sein eigenes unverknüpftes Repository")
        descriptor = os.open(metadata / "phase-checkpoints.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "a+b") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            self.active = True
            self.descriptor = stream.fileno()
            try:
                self.clear_locks()
                if self.command("rev-parse", "--show-toplevel") != str(self.root):
                    raise ValueError("Phasencommits müssen den gesamten eigenen Lead-Ordner erfassen")
                information = metadata / "info"
                information.mkdir(mode=0o700, exist_ok=True)
                write_artifact_file(information / "attributes", b"* -text -filter -ident -working-tree-encoding\n")
                yield self
            finally:
                self.active = False
                self.descriptor = None

    def reference(self, name):
        lines = self.command("for-each-ref", "--format=%(refname) %(objectname)", name).splitlines()
        return next((line.split(" ", 1)[1] for line in lines if line.split(" ", 1)[0] == name), None)

    def point(self, name, commit):
        self.validate_commit(commit)
        self.command("update-ref", name, commit)

    def snapshot(self, message):
        directories = []
        for directory, children, files in os.walk(self.root, followlinks=False):
            if directory == str(self.root):
                children[:] = [name for name in children if name != ".git"]
            elif ".git" in children or ".git" in files:
                raise ValueError("Ein vollständiger Lead-Snapshot darf kein verschachteltes Git-Repository als bloßen Verweis übernehmen")
            if not children and not files:
                directories.append(os.path.relpath(directory, self.root))
        write_artifact_file(self.root / ".lead-directories.json", json_artifact(sorted(directories)))
        self.command("add", "--all", "--force", "--", ".")
        self.command("commit", "--quiet", "--allow-empty", "--no-verify", "-m", message)
        return self.command("rev-parse", "HEAD")

    def validate_commit(self, commit):
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError("Phasenrücksetzung benötigt einen gültigen eigenen Git-Commit")
        if self.command("cat-file", "-t", commit) != "commit":
            raise ValueError("Phasenrücksetzung benötigt einen vorhandenen Git-Commit")

    def restore(self, commit):
        self.validate_commit(commit)
        self.command("reset", "--quiet", "--hard", commit)
        self.command("clean", "--quiet", "-ffdx", "--", ".")
        record = self.root / ".lead-directories.json"
        if record.exists():
            for name in json.loads(read_artifact_file(record)):
                path = self.root / name
                if path.resolve() != path or not path.is_relative_to(self.root) or ".." in path.parts:
                    raise ValueError("Gespeichertes Phasenverzeichnis verlässt den eigenen Lead-Ordner")
                path.mkdir(mode=0o700, parents=True, exist_ok=True)
