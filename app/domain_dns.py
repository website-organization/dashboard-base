import ipaddress
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import dns.exception
import dns.resolver


def lookup_domain(hostname, token, nameserver, port=53):
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers, resolver.port = [nameserver], port
    resolver.timeout, resolver.lifetime = 1.5, 3
    records = {}
    try:
        for kind, name in [("A", hostname), ("AAAA", hostname), ("TXT", "_website-verification." + hostname)]:
            try:
                answers = resolver.resolve(name + ".", kind, search=False)
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
                answers = []
            if kind == "TXT":
                records["verification_found"] = ("website-project=" + token).encode() in [b"".join(answer.strings) for answer in answers]
            else:
                records[kind] = sorted({answer.address for answer in answers})
    except (dns.exception.DNSException, OSError, ValueError):
        return {"resolver": nameserver, "available": False, "records": {}}
    return {"resolver": nameserver, "available": True, "records": records}


def inspect_domain_dns(hostname, token, ipv4, ipv6, nameservers, port=53):
    addresses = {kind: {str(ipaddress.ip_address(value)) for value in values} for kind, values in [("A", ipv4), ("AAAA", ipv6)]}
    if not addresses["A"] or len(nameservers) != 2 or len(set(nameservers)) != 2:
        raise ValueError("Öffentliche Server-Adresse und zwei getrennte DNS-Resolver erforderlich")
    for kind, version in [("A", 4), ("AAAA", 6)]:
        if any(ipaddress.ip_address(value).version != version or not ipaddress.ip_address(value).is_global for value in addresses[kind]):
            raise ValueError("DNS-Ziel muss eine öffentliche Server-Adresse sein")
    with ThreadPoolExecutor(max_workers=2) as executor:
        checks = list(executor.map(lambda server: lookup_domain(hostname, token, server, port), nameservers))
    failures = set()
    for check in checks:
        if not check["available"]:
            failures.add("DNS_UNAVAILABLE")
            continue
        records = check["records"]
        if not records["A"] or set(records["A"]) - addresses["A"]:
            failures.add("IPV4_MISMATCH")
        if set(records["AAAA"]) - addresses["AAAA"]:
            failures.add("IPV6_MISMATCH")
        if not records["verification_found"]:
            failures.add("OWNERSHIP_MISSING")
    return {"status": "FAILED" if failures else "PASSED", "checked_at": datetime.now(UTC).isoformat(), "failures": sorted(failures), "checks": checks}
