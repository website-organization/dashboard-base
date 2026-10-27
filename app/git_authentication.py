import shlex
import sys
from pathlib import Path


def https_git_environment(environment, repository, credential_file):
    if repository != "https://github.com/website-organization/bievjucs-websites.git":
        raise ValueError("Git-Zugang ist ausschließlich für das Website-Repository erlaubt")
    helper = Path(__file__).with_name("git_credential_helper.py").resolve()
    command = "!" + shlex.join([sys.executable, str(helper), str(Path(credential_file).absolute())])
    settings = [("credential.helper", ""), ("credential.helper", command), ("credential.useHttpPath", "true"), ("http.followRedirects", "false")]
    result = dict(environment, GIT_CONFIG_COUNT=str(len(settings)))
    for number, (key, value) in enumerate(settings):
        result[f"GIT_CONFIG_KEY_{number}"] = key
        result[f"GIT_CONFIG_VALUE_{number}"] = value
    return result
