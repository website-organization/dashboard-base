status_labels = {
    "NOT_REQUESTED": "Noch keine Rechnung angefordert",
    "REQUESTED": "Rechnung angefordert",
    "OPEN": "Rechnung offen",
    "PARTIAL": "Teilzahlung eingegangen",
    "PAID": "Bezahlt",
    "OVERPAID": "Überzahlung eingegangen",
    "REVERSED": "Zahlung zurückgebucht",
}
domain_failure_labels = {
    "DNS_UNAVAILABLE": "Eine öffentliche DNS-Abfrage war nicht möglich. Bitte später erneut prüfen.",
    "IPV4_MISMATCH": "Der A-Eintrag zeigt noch nicht ausschließlich auf den angegebenen Server.",
    "IPV6_MISMATCH": "Ein AAAA-Eintrag zeigt auf ein anderes als das vorgesehene IPv6-Ziel.",
    "OWNERSHIP_MISSING": "Der bestätigende TXT-Eintrag fehlt oder enthält noch einen anderen Wert.",
}
domain_status_labels = {
    "NOT_REQUESTED": "Die Domain wurde noch nicht zugeordnet.",
    "WAITING_PAYMENT": "Die Freischaltung wartet auf die bestätigte Zahlung.",
    "WAITING_DNS": "Die erforderlichen DNS-Einträge sind noch nicht bestätigt.",
    "WAITING_PREVIEW": "Die Website-Vorschau muss noch freigegeben werden.",
    "WAITING_CAPACITY": "Die Veröffentlichung wartet auf geeignete Hosting-Kapazität. Eine bestehende Live-Website bleibt erreichbar.",
    "QUEUED": "Die Freischaltung wird vorbereitet.",
    "WAITING_DEPLOYMENT": "Die Domainzuordnung wird übernommen.",
    "VERIFYING": "HTTPS und die ausgelieferte Website werden geprüft.",
    "LIVE": "Ihre Domain ist mit geprüftem HTTPS freigeschaltet.",
    "FAILED": "Die Freischaltung konnte nicht abgeschlossen werden.",
}
