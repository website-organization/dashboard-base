import re

from app.agent_files import AgentFileError, website_path
from app.runner_commands import RunnerCommandError
from app.website_project_files import project_configuration


class SiteValidationError(RunnerCommandError):
    def __init__(self, feedback):
        super().__init__("Generierte Website besteht die vorgeschriebenen Prüfungen nicht")
        self.feedback = feedback


def validation_feedback(diagnostics, root, slug, step):
    content = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", diagnostics).replace(str(root) + "/", "")
    extensions = r"html|css|tsx?|svgz?|json|txt|png|jpe?g|webp|avif|gif|ico|mp4|webm|mp3|ogg|wav|woff2"
    pattern = re.compile(r"all_websites/" + re.escape(slug) + r"/([A-Za-z0-9_.\-/]+\.(?:" + extensions + r"))(?=[\s\"':?()]|$)")
    issues, current = [], None
    for line in content.splitlines():
        match = pattern.search(line)
        if match:
            try:
                current = match[1] if match[1] in project_configuration else website_path(match[1], media=True)
            except AgentFileError:
                current = None
                continue
            if "Dateigrenze verletzt:" in line:
                issues.append({"path": current, "code": "file-limit", "message": "Datei überschreitet 150 Zeilen oder 150 Zeichen pro Zeile"})
            if "[warn]" in line:
                issues.append({"path": current, "code": "prettier-format", "line": 0, "column": 0})
            typed = re.search(r"\((\d+),(\d+)\): error (TS\d+)", line)
            if typed:
                issues.append({"path": current, "code": typed[3], "line": int(typed[1]), "column": int(typed[2])})
            if step == "build":
                issues.append({"path": current, "code": "build-error", "line": 0, "column": 0})
            if step == "format":
                issues.append({"path": current, "code": "formatter-error", "line": 0, "column": 0})
        location = re.match(r"\s*(\d+):(\d+)\s+(?:error|warning)\s+(.+?)\s+([@a-z][a-z0-9_/@-]+)\s*$", line)
        if current and location:
            issues.append({"path": current, "code": location[4], "line": int(location[1]), "column": int(location[2]), "message": location[3][:300]})
    return {"step": step, "issues": issues}
