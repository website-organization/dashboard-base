import json
import sys

from app.gmail_credentials import gmail_scopes


def configure_own_runtime_files(application, directory):
    files = {
        "gmail.json": {
            "client_id": "own-client",
            "client_secret": "own-secret",
            "refresh_token": "own-refresh",
            "email": "own-e2e@example.invalid",
            "scopes": sorted(gmail_scopes),
        },
        "git.json": {"username": "own-e2e", "token": "a" * 20},
        "auth.json": {"auth_mode": "chatgpt", "tokens": {"access_token": "own-isolated-auth-fixture"}},
    }
    for name, value in files.items():
        path = directory / name
        path.write_text(json.dumps(value))
        path.chmod(0o600)
    application.config.update(
        GMAIL_CREDENTIALS_FILE=str(directory / "gmail.json"),
        WEBSITE_RUNNER_DIRECTORY=str(directory / "uncreated-private-runner"),
        WEBSITE_REPOSITORY_URL="https://github.com/website-organization/bievjucs-websites.git",
        WEBSITE_GIT_CREDENTIAL_FILE=str(directory / "git.json"),
        WEBSITE_GIT_KEY_FILE=None,
        WEBSITE_GIT_HOSTS_FILE=None,
        CODEX_BINARY=sys.executable,
        CODEX_HOME=str(directory),
        WEBSITE_PUBLISH_KEY_FILE=None,
        WEBSITE_PUBLISH_HOSTS_FILE=None,
    )
