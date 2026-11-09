import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

local = Path(".local").resolve()
local.mkdir(mode=0o700, exist_ok=True)
postgresql = Path(os.environ.get("POSTGRES_BIN", "/usr/lib/postgresql/14/bin"))


def run(*arguments, **keywords):
    subprocess.run([str(argument) for argument in arguments], check=True, **keywords)


def private_file(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as output:
        output.write(value)


def initialize():
    for name in ("website-previews", "website-artifacts"):
        (local / name).mkdir(mode=0o755, exist_ok=True)
    if not (local / "master-key").exists():
        private_file(local / "master-key", secrets.token_urlsafe(32))
    if not (local / "database-password").exists():
        private_file(local / "database-password", secrets.token_urlsafe(32))
    if not (local / "dev.env").exists():
        password = (local / "database-password").read_text()
        private_file(
            local / "dev.env",
            f"DATABASE_URL=postgresql+psycopg://dashboard:{password}@127.0.0.1:55432/dashboard\n"
            "MASTER_KEY_FILE=/run/secrets/master-key\nINITIAL_ADMIN_BOOTSTRAP=true\nCOOKIE_SECURE=false\n",
        )
    print("Lokale Konfiguration vorhanden; Geheimnisse bleiben unversioniert.")


def database_up():
    initialize()
    if not (local / "postgres/PG_VERSION").exists():
        run(
            postgresql / "initdb",
            "-D",
            local / "postgres",
            "-U",
            "dashboard",
            "--auth-host=scram-sha-256",
            "--auth-local=trust",
            f"--pwfile={local / 'database-password'}",
        )
    if subprocess.run([str(postgresql / "pg_ctl"), "-D", str(local / "postgres"), "status"], capture_output=True).returncode != 0:
        run(postgresql / "pg_ctl", "-D", local / "postgres", "-l", local / "postgres.log", "-o", f"-h 127.0.0.1 -p 55432 -k {local}", "-w", "start")
    environment = os.environ | {"PGPASSWORD": (local / "database-password").read_text()}
    existing = subprocess.check_output(
        [
            str(postgresql / "psql"),
            "-h",
            "127.0.0.1",
            "-p",
            "55432",
            "-U",
            "dashboard",
            "-d",
            "postgres",
            "-Atc",
            "SELECT 1 FROM pg_database WHERE datname='dashboard'",
        ],
        env=environment,
    ).strip()
    if not existing:
        run(postgresql / "createdb", "-h", "127.0.0.1", "-p", "55432", "-U", "dashboard", "dashboard", env=environment)


if sys.argv[1] == "initialize":
    initialize()
elif sys.argv[1] == "database-up":
    if not shutil.which(str(postgresql / "postgres")):
        raise SystemExit("POSTGRES_BIN muss auf eine lokale PostgreSQL-Installation zeigen")
    database_up()
elif sys.argv[1] == "database-down":
    run(postgresql / "pg_ctl", "-D", local / "postgres", "-m", "fast", "-w", "stop")
else:
    raise SystemExit("Unbekannter Befehl")
