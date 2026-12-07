import hashlib
from pathlib import Path

from app.build_artifact_files import read_artifact_file, write_artifact_file
from app.build_artifact_layout import phase_artifact_directory
from app.website_project_results import project_phase_directory


class PhaseStateFiles:
    def __init__(self, directory, manifest, state=None):
        self.directory, self.manifest, self.state = directory, manifest, state
        self.index = manifest.setdefault("state_objects", {}) if state is not None else manifest.get("state_objects", {})
        self.written = set()

    def store(self, content):
        digest = hashlib.sha256(content).hexdigest()
        reference = self.index.get(digest)
        if reference is None or not (self.directory / reference["file"]).exists():
            pipeline = self.state.get("pipeline", {})
            number, phase = pipeline.get("round", 1), pipeline.get("phase", 0)
            destination = (
                project_phase_directory(self.directory, number, phase, pipeline.get("policy", 1))
                if self.state.get("independent_website")
                else phase_artifact_directory(self.directory, number, phase + 1)
            )
            path = destination / (digest + ".body")
            reference = {"file": path.relative_to(self.directory).as_posix(), "sha256": digest, "bytes": len(content)}
            if not path.exists():
                write_artifact_file(path, content)
            self.index[digest] = reference
        if digest not in self.written and self.read(reference) != content:
            raise ValueError("Phasendatei wurde unter derselben Prüfsumme verändert")
        self.written.add(digest)
        return reference

    def read(self, reference):
        relative = Path(reference["file"])
        digest = reference["sha256"]
        if relative.is_absolute() or ".." in relative.parts or relative.name != digest + ".body":
            raise ValueError("Zustandsverweis verlässt den eigenen Auftragsordner")
        path = self.directory / relative
        if path.resolve() != path:
            raise ValueError("Zustandsdaten dürfen keine Verknüpfungen verwenden")
        content = read_artifact_file(path, maximum=reference["bytes"])
        if len(content) != reference["bytes"] or hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("Phasendaten widersprechen ihrer Prüfsumme")
        return content
