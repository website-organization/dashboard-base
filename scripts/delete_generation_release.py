import fcntl
import json
import re
import shutil
import sys
from pathlib import Path

location, slug, commit, retained_json = sys.argv[1:]
retained = json.loads(retained_json)
if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 80:
    raise ValueError("Ungültiger Website-Ordner")
if not re.fullmatch(r"[a-f0-9]{40}", commit) or not isinstance(retained, list):
    raise ValueError("Versionsgebundener Löschumfang fehlt")
if any(not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value) for value in retained) or commit in retained:
    raise ValueError("Verwendete Vorschauversion darf nicht gelöscht werden")
root = Path(location)
if not root.is_absolute() or root.resolve() != root or not root.is_dir():
    raise ValueError("Ungültiger Vorschau-Speicher")
locks = root / ".locks"
locks.mkdir(exist_ok=True)
lock = locks / (slug + ".lock")
if locks.is_symlink() or lock.is_symlink():
    raise ValueError("Vorschau-Sperre darf keine Verknüpfung sein")
with lock.open("a+b") as stream:
    fcntl.flock(stream, fcntl.LOCK_EX)
    locations = [root / slug]
    for name in (".deleted", ".retiring"):
        parent = root / name
        if parent.is_symlink():
            raise ValueError("Vorschauarchiv darf keine Verknüpfung sein")
        if parent.exists():
            locations.extend(
                path for path in parent.iterdir() if re.fullmatch(re.escape(slug) + r"-(?:[a-f0-9]{32}|[0-9]{12}-[a-f0-9]{40})", path.name)
            )
    for site in locations:
        if site.is_symlink() or (site / "releases").is_symlink():
            raise ValueError("Vorschauversionen dürfen keine Verzeichnisverknüpfungen sein")
        releases = site / "releases"
        if not releases.exists():
            continue
        current = site / "current"
        active = None
        if current.is_symlink():
            target = current.readlink()
            if len(target.parts) != 2 or target.parts[0] != "releases" or not re.fullmatch(r"[0-9]{12}-[a-f0-9]{40}", target.parts[1]):
                raise ValueError("Aktive Vorschau hat ein fremdes Versionsziel")
            active = target.parts[1][13:]
        if active == commit:
            current.unlink()
        for path in releases.glob("*-" + commit):
            if not re.fullmatch(r"[0-9]{12}-[a-f0-9]{40}", path.name) or path.is_symlink():
                raise ValueError("Ungültiger versionsgebundener Löschpfad")
            shutil.rmtree(path)
        candidates = [path for path in releases.iterdir() if re.fullmatch(r"[0-9]{12}-[a-f0-9]{40}", path.name) and path.name[13:] in retained]
        if active == commit and candidates:
            previous = max(candidates, key=lambda path: path.name)
            if previous.is_symlink() or not previous.is_dir():
                raise ValueError("Verbleibende Vorschauversion ist ungültig")
            current.symlink_to("releases/" + previous.name)
        if not any(releases.iterdir()):
            shutil.rmtree(site)
print("Zugeordnete Vorschauversionen entfernt; andere Versionen bleiben erhalten")
