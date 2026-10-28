import shlex
import sys
from pathlib import Path


def https_git_environment(environment, repository, credential_file):
    repositories = {
        "https://github.com/website-organization/bievjucs-websites.git": "website-organization/bievjucs-websites.git",
        "https://github.com/website-organization/bievjucs-websites-devops.git": "website-organization/bievjucs-websites-devops.git",
    }
    if repository not in repositories:
        raise ValueError("Git-Zugang ist ausschließlich für die Website-Repositories erlaubt")
    helper = Path(__file__).with_name("git_credential_helper.py").resolve()
    command = "!" + shlex.join([sys.executable, str(helper), str(Path(credential_file).absolute()), repositories[repository]])
    settings = [("credential.helper", ""), ("credential.helper", command), ("credential.useHttpPath", "true"), ("http.followRedirects", "false")]
    result = dict(environment, GIT_CONFIG_COUNT=str(len(settings)))
    for number, (key, value) in enumerate(settings):
        result[f"GIT_CONFIG_KEY_{number}"] = key
        result[f"GIT_CONFIG_VALUE_{number}"] = value
    return result
