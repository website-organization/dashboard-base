import os
import re
import signal
import subprocess
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from flask import current_app

from app.bank_errors import BankAuthorizationRequired, BankConfigurationError, BankProviderError


class AqBankingClient:
    def __init__(self, configuration):
        self.configuration = configuration
        self.binary = Path(current_app.config.get("AQBANKING_BINARY", "/opt/banking/bin/aqbanking-cli"))
        self.command = [str(self.binary), "--cfgdir=" + str(configuration["directory"]), "--noninteractive", "--acceptvalidcerts"]
        self.environment = {
            "PATH": str(self.binary.parent) + ":/usr/bin:/bin",
            "LD_LIBRARY_PATH": str(self.binary.parent.parent / "lib"),
            "HOME": str(configuration["directory"].parent),
            "LANG": "C.UTF-8",
        }
        output = self.run(["versions"])
        versions = [rb"(?m)^\s*AqBanking\s*:\s*6\.9\.2\.0\s*$", rb"(?m)^\s*Gwenhywfar\s*:\s*5\.14\.1\.0\s*$"]
        if not all(re.search(pattern, output) for pattern in versions):
            raise BankConfigurationError("Banking benötigt die geprüften Versionen AqBanking 6.9.2 und Gwenhywfar 5.14.1")
        if configuration["pin_file"]:
            self.command.append("--pinfile=" + configuration["pin_file"])

    def run(self, arguments):
        try:
            with TemporaryFile() as output, TemporaryFile() as diagnostics:
                process = subprocess.Popen(
                    [*self.command, *arguments],
                    env=self.environment,
                    cwd=self.configuration["directory"],
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=diagnostics,
                    start_new_session=True,
                    umask=0o077,
                )
                try:
                    process.wait(timeout=current_app.config.get("BANK_TIMEOUT", 90))
                except BaseException:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                    raise
                if process.returncode:
                    diagnostics.seek(0)
                    failure = diagnostics.read(1024 * 1024).lower()
                    authorization = (
                        rb"\b(?:9340|9910|9930|9931|9941|9942|9943|9951)\b"
                        rb"|invalid pin|bad pin|pin invalid|pin (?:falsch|ung.ltig)|tan (?:required|erforderlich)"
                    )
                    if re.search(authorization, failure):
                        raise BankAuthorizationRequired("Bankanmeldung oder persönliche Freigabe muss geprüft werden")
                    raise BankProviderError("Bankabruf fehlgeschlagen oder Freigabe erforderlich")
                output.seek(0)
                return output.read(65537)
        except (OSError, subprocess.TimeoutExpired):
            raise BankProviderError("AqBanking ist nicht erreichbar oder benötigt eine Freigabe") from None

    def statements(self, first_date, last_date):
        identifier = "--aid=" + str(self.configuration["account_id"])
        account = self.run(["listaccounts", identifier, "--template=$(iban)"]).splitlines()
        if len(account) != 2 or account[1].strip() != self.configuration["iban"].encode():
            raise BankConfigurationError("AqBanking-Konto und konfigurierte IBAN stimmen nicht überein")
        with TemporaryDirectory(prefix="bank-statement-") as temporary:
            context = Path(temporary) / "context"
            output = Path(temporary) / "statements.xml"
            self.run(
                [
                    "request",
                    "--transactions",
                    identifier,
                    "--fromdate=" + first_date.strftime("%Y%m%d"),
                    "--todate=" + last_date.strftime("%Y%m%d"),
                    "--ctxfile=" + str(context),
                ]
            )
            if not context.is_file() or context.stat().st_size > 16 * 1024 * 1024:
                raise BankProviderError("Begrenzter Bankabruf fehlt")
            self.run(
                [
                    "export",
                    identifier,
                    "--ctxfile=" + str(context),
                    "--exporter=xmldb",
                    "--profile=default",
                    "--transactiontype=statement",
                    "--outfile=" + str(output),
                ]
            )
            if not output.is_file() or output.stat().st_size > 16 * 1024 * 1024:
                raise BankProviderError("Begrenzte Umsatzdatei fehlt")
            return output.read_bytes()
