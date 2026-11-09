import ipaddress
import re

import idna

from app.mock_catalog import mock_live_hostnames


def domain_hostname(value):
    if not isinstance(value, str) or not value or value != value.strip() or any(ord(character) < 33 for character in value):
        raise ValueError("Domainnamen ohne URL, Leerzeichen oder Pfad angeben")
    try:
        hostname = idna.encode(value, uts46=True, std3_rules=True).decode("ascii").removesuffix(".")
    except UnicodeError:
        raise ValueError("Domainname ist ungültig") from None
    labels = hostname.split(".")
    if (
        len(labels) < 2
        or len("_website-verification." + hostname) > 253
        or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
        or not re.fullmatch(r"[a-z][a-z0-9-]*", labels[-1])
        or labels[-1] in {"localhost", "local", "internal", "invalid", "test", "example", "onion"}
        or hostname == "bievjucs-websites.de"
        or hostname.endswith(".bievjucs-websites.de")
        and hostname not in mock_live_hostnames
    ):
        raise ValueError("Öffentliche Kundendomain außerhalb der Dashboard- und Vorschau-Domain erforderlich")
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        return hostname
    raise ValueError("Domainnamen statt IP-Adresse angeben")
