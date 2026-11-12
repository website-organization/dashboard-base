hashes = {
    "app/test_cases/mock_step_queued.py": "29415dae619e5e0442c6a3a854b195b1062ee7f2208ad2afc7e230e7b1f39e45",
    "app/mock_step_plan.py": "1686ed67a8cd2463a35a8af9b653b015b8b48a8b2ef4b67571429a50a4e190fd",
    "app/mock_step_values.py": "113b9ec2d1fdf87a938d4cf40dd9a716bad6b0822657518cc8ab4950447e745a",
    "app/mock_step_evidence.py": "d266912027d7867316c3b0dec9f2f1a170b0174adeecc95708ea599f8a98f256",
    "app/mock_step_records.py": "7596c0c477b88a458154a6b408ed46871fdaea8bcb1af943664cd799aa6387cc",
    "app/mock_step_runtime.py": "1eaad321066fbdcb960b63e74c6d6def502d9dfb78fa2f7fbe91782eaa87ba7a",
    "app/test_cases/mock_step_plan.py": "b24ca9ef513766d37d82e9f9e7c44342dad71514af3521ebec8dacb50d7ffdbc",
    "app/test_cases/mock_step_values.py": "81b9d1a2dc2f38e4ea211d27f7c1ed844829b1f094bcdfe765602bfad31f0d26",
    "app/test_cases/mock_step_evidence.py": "24183e62743821594251f2fa6f5dfad4dd54b365a853562e9330bf2404d5e739",
    "app/test_cases/mock_step_records.py": "d39ac667f20a6324ce1cd0df659f8e6cd34e6208389fa9bc7ff5022970df7083",
    "app/test_cases/mock_step_fixtures.py": "ed92bb2c6e90cd974b0334195e48337b998a72adfa888dfe35ce62e2294477c7",
    "app/unit_phase_groups.py": "7eaf02424a4f63d7acf05773586949452cc2fccb7d899e3a1a9ebee19f05649e",
    "app/unit_phase_names.py": "78e4ffe0e76e54fa2ce82cc26fcb46d73a0735436fc5461454f355fe6fe9e5b9",
    "app/unit_groups.py": "47c4741473189c0b911c54095271ae7bf91eab1b02719266633e51647d9b140a",
}

checks = {
    "queued": ("entered-phase-waits-before-first-execution-and-total-duration-includes-actual-queue-time", 1),
    "queue_replay": ("queue-replay-preserves-pending-active-and-terminal-evidence-and-rejects-overlapping-other-phase", 8),
    "unexecuted": ("unexecuted-queued-phase-can-stop-with-reason-but-never-claim-success-or-cleanup-retry", 10),
    "plan": ("independent-website-plans-have-own-setup-acceptance-cleanup-and-no-payment-or-live-dependency", 16),
    "next": ("selected-website-successor-keeps-original-action-contract-and-skips-only-unselected-phases", 99),
    "short_complete": ("short-website-completion-requires-exact-selected-owned-evidence-without-retrofitting-full-flow", 14),
    "full_complete": ("phase-completion-requires-all-actual-owned-results-and-preserves-existing-failure", 9),
    "time": ("phase-timestamps-require-actual-timezone-and-known-measurement-version", 22),
    "shape": ("phase-entry-shape-rejects-corrupted-timing-counters-and-multiple-active-steps", 27),
    "count": ("phase-list-limit-and-terminal-clock-reversal-never-fabricate-duration", 5),
    "wait": ("phase-wait-and-resume-preserve-actual-first-start-and-original-entries", 1),
    "failure": ("phase-failure-keeps-earlier-result-and-never-invents-unstarted-success", 3),
    "cleanup": ("cleanup-retry-retains-first-start-errors-and-single-terminal-result", 1),
    "duration": ("phase-duration-millisecond-neighbors-and-backward-clock-are-exact", 15),
    "transitions": ("phase-transitions-reject-unknown-states-and-overlapping-own-execution", 7),
    "legacy": ("phase-history-distinguishes-unknown-legacy-from-actual-unstarted-plan", 3),
    "record": ("phase-records-keep-actual-order-modes-and-failure-without-future-success", 1),
    "corrupt": ("corrupted-or-foreign-phase-evidence-is-unknown-instead-of-false-pass", 7),
    "mode": ("phase-plan-has-exact-owned-site-steps-and-explicit-mock-boundaries", 19),
}

decisions = [
    (
        "app/mock_step_evidence.py",
        "queue_step",
        "Tatsächlichen Phaseneintritt einmalig als wartend mit null Aufrufen speichern; erste Ausführung und Abbruch unterscheiden.",
        ["queued", "queue_replay", "unexecuted"],
    ),
    (
        "app/mock_step_plan.py",
        "website_scenario",
        "Bekannte Auswahl und unveränderte Altbericht-Vorgabe; falsche Typen und fremde Kennungen abweisen.",
        ["plan"],
    ),
    (
        "app/mock_step_plan.py",
        "case_step_plan",
        "Beide festen Slugs, beide unabhängigen Kurzpläne und ursprüngliche Gesamtreihenfolge; Rückgabe ist eigene Kopie.",
        ["plan", "mode"],
    ),
    (
        "app/mock_step_plan.py",
        "next_case_step",
        "Alle ausgewählten und ausgeschlossenen Phasen für beide Slugs; ursprünglicher Aktionsfolgeschritt bleibt Pflicht.",
        ["next"],
    ),
    (
        "app/mock_step_plan.py",
        "step_mode",
        "Nur Zahlung gemockt und Rechnungsversand teilweise gemockt; alle anderen bekannten Phasen echt kennzeichnen.",
        ["mode"],
    ),
    (
        "app/mock_step_values.py",
        "measured_report",
        "Nur Ganzzahl1 als bekannte Messfassung; boolesche, textuelle, fehlende und fremde Fassungen abweisen.",
        ["time"],
    ),
    (
        "app/mock_step_values.py",
        "step_datetime",
        "Tatsächliche Zeitzone erforderlich; äquivalente Zonen sowie fehlende, leere und ungültige Eingaben prüfen.",
        ["time"],
    ),
    (
        "app/mock_step_values.py",
        "step_duration",
        "Millisekunden ohne Fließkomma-Rundungsverlust einschließlich1,001s; rückwärts gestellte Uhr ergibt keine Dauer.",
        ["duration"],
    ),
    (
        "app/mock_step_values.py",
        "checked_step_entries",
        "Exakte Form und eigene Schritte; null Aufrufe nur wartend oder begründet beendet, niemals bestanden;15Einträge±1.",
        ["shape", "count", "queued", "unexecuted"],
    ),
    (
        "app/mock_step_evidence.py",
        "start_step",
        "Erster tatsächlicher Start bleibt bei Wiederaufnahme erhalten; kein Neustart terminaler oder überlappender Phase.",
        ["wait", "transitions"],
    ),
    (
        "app/mock_step_evidence.py",
        "finish_step",
        "Nur gestartete Phase beenden; fehlende Phase nicht erfinden und terminalen Nachweis bei Wiederholung erhalten.",
        ["failure", "transitions", "duration"],
    ),
    (
        "app/mock_step_evidence.py",
        "wait_step",
        "Warten und Bereinigungswiederholung bewahren Start, frühere Ergebnisse und letzten Fehler; terminal bleibt unverändert.",
        ["wait", "cleanup", "transitions"],
    ),
    (
        "app/mock_step_records.py",
        "recorded_steps",
        "Geordnete tatsächliche Werte lesen; neue ungestartete von alten unbekannten und beschädigten Phasen unterscheiden.",
        ["legacy", "record", "corrupt"],
    ),
    (
        "app/mock_step_records.py",
        "recorded_cleanup",
        "Alten Berichten keine Bereinigungszeit erfinden; neue ungestartete und beschädigte Nachweise getrennt lesen.",
        ["legacy", "corrupt"],
    ),
    (
        "app/mock_step_runtime.py",
        "complete_step_evidence",
        "Nur exakte geordnete eigene Phasen des ausgewählten Plans bestehen; fehlende, fremde und fehlgeschlagene Nachweise abweisen.",
        ["short_complete", "full_complete"],
    ),
]

reviews = {
    ("dashboard-base", source, name): {
        "hashes": hashes,
        "reason": reason,
        "limits": [
            "Kontrollierte Zeit-/Nachweiseingaben sind keine tatsächliche Website-Erstellung; diese bleibt eigene E2E-Abnahme.",
            "SQL-Transaktionen, Leasebindung, Rollen und Cursor sind separat als PostgreSQL-Integration geprüft; UI separat im Browser.",
        ],
        "evidence": {"unit": [{"id": "website-phases-" + checks[key][0], "cases": checks[key][1]} for key in required]},
    }
    for source, name, reason, required in decisions
}
