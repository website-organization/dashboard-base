import json
import os
import re
import stat
from datetime import date
from pathlib import Path

from flask import current_app

from app.bank_errors import BankConfigurationError


def protected_file(path):
    attributes = path.stat()
    if not stat.S_ISREG(attributes.st_mode) or attributes.st_mode & 0o137 or attributes.st_size > 65536:
        raise BankConfigurationError("Bankkonfiguration ist nicht ausreichend geschützt")


def banking_configuration():
    location = current_app.config.get("BANK_CONFIG_FILE")
    if not location:
        raise BankConfigurationError("Bankzugang ist nicht eingerichtet")
    try:
        path = Path(location)
        protected_file(path)
        value = json.loads(path.read_text())
        if not isinstance(value, dict) or set(value) != {"directory", "pin_file", "account_id", "iban", "first_date", "interval_seconds"}:
            raise ValueError()
        iban = value["iban"]
        if not isinstance(iban, str) or not re.fullmatch(r"DE\d{20}", iban):
            raise ValueError()
        rearranged = iban[4:] + iban[:4]
        if int("".join(str(ord(character) - 55) if character.isalpha() else character for character in rearranged)) % 97 != 1:
            raise ValueError()
        if type(value["account_id"]) is not int or not 1 <= value["account_id"] <= 2147483647:
            raise ValueError()
        if type(value["interval_seconds"]) is not int or not 300 <= value["interval_seconds"] <= 86400:
            raise ValueError()
        first_date = date.fromisoformat(value["first_date"])
        if first_date > date.today():
            raise ValueError()
        if not isinstance(value["directory"], str) or not Path(value["directory"]).is_absolute():
            raise ValueError()
        directory = Path(value["directory"])
        attributes = directory.stat()
        if directory.is_symlink() or not stat.S_ISDIR(attributes.st_mode) or attributes.st_mode & 0o077 or attributes.st_uid != os.getuid():
            raise BankConfigurationError("AqBanking-Verzeichnis benötigt eigene Zugriffsrechte 0700")
        if value["pin_file"] is not None:
            if not isinstance(value["pin_file"], str) or not Path(value["pin_file"]).is_absolute():
                raise ValueError()
            protected_file(Path(value["pin_file"]))
        return {**value, "directory": directory.resolve(), "first_date": first_date}
    except (OSError, ValueError, TypeError, KeyError):
        raise BankConfigurationError("Bankkonfiguration ist unvollständig oder nicht lesbar") from None
