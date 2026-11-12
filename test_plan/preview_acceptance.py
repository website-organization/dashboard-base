behaviors = [
    {
        "id": "actual-preview-approval-and-customer-acceptance",
        "catalog_group": "identity",
        "purpose": "Adminfreigabe und Kundenannahme an genau einen gespeicherten Build, Healthcheck und exportiertes Website-Paket binden",
        "sources": [
            "app/preview_approval.py",
            "app/preview_approval_state.py",
            "app/portal_candidate.py",
            "app/portal_acceptance.py",
            "app/portal_acceptance_state.py",
            "app/website_publication.py",
            "app/website_artifact.py",
            "app/artifact_archive.py",
            "app/preview_version_lock.py",
        ],
        "expected": "Nur aktuelle autorisierte Version annehmen; veränderte Pakete, fremde/abgelaufene Tokens und widerrufene Zugänge ablehnen",
        "input_classes": [
            "echte Admin- und Portal-API-Anmeldung, vollständige/unvollständige Prüfungsbestätigung",
            "explizite Bestätigung, falsche/fremde/abgelaufene signierte Version und Kennungsrotation",
            "fehlender/veralteter/fehlgeschlagener/fremder Healthcheck",
            "geänderte Quelldaten, fehlgeschlagene Build-Prüfung und nachträglich geänderte tatsächliche Paketbytes",
            "Dateisystem- und Build-Sperre, idempotente Wiederholung und zwei echte parallele Annahmeanfragen",
            "geänderter gespeicherter Digest verhindert weitere Bestellfreigabe",
        ],
        "dependencies": [
            "echte PostgreSQL-Schemas, tatsächliche temporäre Website-Dateien, versionierte Symlinks und exportierte Tar-Archive",
            "gespeicherter Healthcheck und Prüfungsbestätigungen als kontrollierte Voraussetzungen, keine Behauptung echter TLS-/Browser-Abnahme",
            "echter Mail-Queue-Eintrag in isolierter Datenbank ohne laufenden Worker; keine Kundenmail über diese Integrationsprüfung versenden",
        ],
        "state_changes": "Genau ein Annahmenachweis und ein Audit je Version; Wiederholung ohne doppelten Versandauftrag",
        "integration_cases": [
            "integration.preview_acceptance.ActualPreviewAcceptanceCases",
            "integration.preview_security.ActualPreviewSecurityCases",
            "integration.preview_concurrency.ActualPreviewConcurrencyCases",
        ],
        "additional_required": [
            "Konkrete angenommene Version in Rechnungs-/Domainfreigabe und Vorschau-Löschung mit erhaltener Liveseite gesondert prüfen",
            "Tatsächliche manuelle Browserprüfung, DNS/TLS und vollständige Veröffentlichungs-/Versandkette in E2E abnehmen",
        ],
    }
]
