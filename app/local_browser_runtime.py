import os
import pwd
import stat
from pathlib import Path


def prepare_browser_directory(path, user, mode):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Lokale Browserablage darf keine Verknüpfung enthalten")
    path.mkdir(parents=True, exist_ok=True, mode=mode)
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        attributes = os.fstat(descriptor)
        if not stat.S_ISDIR(attributes.st_mode) or attributes.st_uid not in {0, user.pw_uid}:
            raise ValueError("Lokale Browserablage besitzt einen fremden Eigentümer")
        os.fchown(descriptor, user.pw_uid, user.pw_gid)
        os.fchmod(descriptor, mode)
    finally:
        os.close(descriptor)


def local_browser_runtime():
    if os.environ.get("LOCAL_BROWSER_RUNNER") != "true":
        return None
    if os.environ.get("DASHBOARD_RELEASE", "local") != "local" or os.geteuid() != 0:
        raise ValueError("Lokaler Browserstart benötigt ausschließlich den lokalen Bootstrap-Prozess")
    application, browser = pwd.getpwnam("dashboard"), pwd.getpwnam("mock-browser")
    if not application.pw_uid or not browser.pw_uid or application.pw_uid == browser.pw_uid or application.pw_gid != browser.pw_gid:
        raise ValueError("Lokale Anwendung und Browser benötigen getrennte Benutzer mit gemeinsamer Gruppe")
    if int(os.environ.get("MOCK_BROWSER_UID", "10002")) != browser.pw_uid:
        raise ValueError("Browserkennung und erwarteter Belegeigentümer unterscheiden sich")
    for name, root, user, mode in [
        ("MOCK_BROWSER_REQUESTS", "/run/mock-browser/requests", application, 0o750),
        ("MOCK_BROWSER_RESPONSES", "/run/mock-browser/responses", browser, 0o770),
    ]:
        if os.environ.get(name) != root + "/jobs":
            raise ValueError("Lokaler Browser benötigt seine zugeordneten gemeinsamen Volumes")
        prepare_browser_directory(Path(root), user, mode)
        prepare_browser_directory(Path(root) / "jobs", user, mode)
    ready = Path(os.environ["MOCK_BROWSER_RESPONSES"]) / ".ready"
    if ready.is_symlink():
        raise ValueError("Browserbereitschaft darf keine Verknüpfung sein")
    if ready.exists():
        attributes = ready.stat()
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != browser.pw_uid:
            raise ValueError("Browserbereitschaft besitzt einen fremden Eigentümer")
        ready.unlink()
    environment = dict(os.environ)
    return {
        "application": {
            "user": application.pw_uid,
            "group": application.pw_gid,
            "extra_groups": [],
            "env": {**environment, "HOME": application.pw_dir},
        },
        "browser": {
            "user": browser.pw_uid,
            "group": browser.pw_gid,
            "extra_groups": [],
            "env": {**environment, "HOME": "/tmp", "SSL_CERT_FILE": "/etc/ssl/certs/ca-certificates.crt"},
        },
    }
