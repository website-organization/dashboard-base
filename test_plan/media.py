behaviors = [
    {
        "id": "real-media-parsing-and-decoding",
        "catalog_group": "portal",
        "purpose": "Tatsächliche PDF-/Bild-/Videoinhalte vor Verarbeitung prüfen und ohne unechte Erfolgsmeldung auswerten",
        "sources": [
            "app/portal_documents.py",
            "app/document_process.py",
            "app/portal_uploads.py",
            "app/portal_video.py",
            "app/video_process.py",
            "app/media_formats.py",
            "app/media_test_report.py",
        ],
        "expected": "Ungültige Medien vor Auftragserstellung abweisen; echte Texte, Seitenbilder und decodierbare Videobildspur nachweisen",
        "input_classes": [
            "PDF-Text versus reine Rasterseiten, beschädigt/verschlüsselt, Einzel-/Gesamtseiten 19/20/21",
            "mehr als 32000 Zeichen mit tatsächlicher Begrenzung und sichtbarem Kürzungshinweis",
            "MP4/WebM, falscher Container, Audio ohne Bildspur, beschädigte/trunkierte Inhalte",
            "Videobildkante 4095/4096/4097, tatsächliche Dateigröße 20 MiB ±1 Byte",
            "belegter Decoderplatz, ausschließlich lokale Dateiprotokolle, unbekannte Operation",
            "Bild-Header über Dimensionsgrenze und fehlende tatsächliche Pixeldaten trotz gültiger Struktur-CRC",
        ],
        "dependencies": [
            "tatsächliche ffmpeg/ffprobe/Poppler-Werkzeuge mit protokollierter Version",
            "eigene temporäre Dateien, privater Seitenbildmodus, aktuelle hashgeprüfte Anwendungsquellen und bereinigte Dienstumgebung",
        ],
        "state_changes": "Parserartefakte nur temporär; ungültige Portalanhänge erzeugen weder Auftrag, Anhang noch Job",
        "unit_cases": [
            "portal-bomb-dimensions-and-truncated-pixel-payload-fail-closed",
            "app.test_cases.media_processes.MediaProcessCases",
            "app.test_cases.media_report_protocol.MediaReportProtocolCases",
        ],
        "integration_cases": [
            "integration.media_documents.ActualDocumentToolCases",
            "integration.media_video.ActualVideoToolCases",
            "integration.portal_upload_errors.ActualPortalImageFailureCases",
            "integration.media_limits.ActualMediaResourceLimitCases",
        ],
        "additional_required": [
            "Subprozessfehler/Timeouts/Ausgabegrenzen sind an der Werkzeuggrenze kontrolliert, nicht als echte erfolgreiche Parserläufe geprüft",
            "Kernel-Limits der tatsächlichen Werkzeuge nach exec über eigene blockierte FIFO und /proc geprüft; Kindprozesse danach beendet",
            "Tatsächliche PDF-/Video-Nutzung durch Agent, Git, Build und Veröffentlichung in E2E abnehmen",
        ],
    }
]
