import hashlib
import subprocess
from pathlib import Path


def snapshot():
    return {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for frontend in ["admin", "freelancer"]
        for path in (Path("frontends") / frontend / "generated").rglob("*.ts")
    }


before = snapshot()
subprocess.run(["just", "generate-openapi"], check=True)
if not before or snapshot() != before:
    raise SystemExit("Generierte Clients fehlen oder sind nicht aktuell")
print("Wiederholte Generierung liefert identische Clients und Typen.")
