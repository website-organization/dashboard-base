prefix = "retirement-"
hashes = {
    "app/github_workflow.py": "5668afcdcebd3e1dc7545c181a12184f7ebc9d52e9bebdae4634af1f8153e628",
    "app/demo_workflow.py": "0ce68eef442e681e9f068cefaef190ac125a98c015317dbcdb2c00450eebf216",
    "app/test_cases/workflow_http_fixtures.py": "fba7940f00c4c745538864c57d629ca2d31c52c29dffd9c1629c14e1c97a23f8",
    "app/test_cases/workflow_transport.py": "83d901a89c31ceb917ff0119ebfcdce7c9ceebdc25ea2a04b3a808e21b2e4b36",
    "app/test_cases/workflow_matching.py": "f98653975a1b9075289ab589b765a47596a3ff40e1efa47a031495e17c83ebdd",
    "app/test_cases/workflow_state_fixtures.py": "08de039cfe285c81506a3990c9c2344a8b1c0c02dd771aa435232e9dc0142608",
    "app/test_cases/workflow_state.py": "f53e3b2eebc73ff3480a3e36113d100fb65f1aa084e1044ecff3dca8070c9e77",
    "app/test_cases/workflow_failures.py": "0e69ee2ef8d2fbe88b0405eeba26cc1ac03752cb7941c9945c3d256c792a15fa",
    "app/unit_groups.py": "83af67c609522b4b0432fa3bd56c0ee95d108a30f807ea67c95c13560f83eff8",
    "app/unit_retirement_names.py": "d979059b58d914cdce1955938d80614f1a4f98ab0759814d1d2d6490bdcc8419",
}

transport = [
    {"id": prefix + "workflow-transport-binds-repository-credentials-fixed-host-and-exact-json", "cases": 1},
    {"id": prefix + "workflow-transport-exact-body-limit-and-malformed-json-never-become-partial-success", "cases": 6},
    {"id": prefix + "workflow-http-and-transport-errors-preserve-only-status-and-close-without-retry", "cases": 13},
    {"id": prefix + "workflow-missing-or-unprotected-credentials-and-foreign-scope-never-open-connection", "cases": 7},
]

matching = [
    {"id": prefix + "workflow-matching-paginates-fixed-scope-and-ignores-foreign-failed-and-noninteger-ids", "cases": 1},
    {"id": prefix + "workflow-matching-empty-short-and-ten-full-pages-are-distinct-bounded-outcomes", "cases": 2},
    {"id": prefix + "workflow-matching-malformed-provider-pages-never-become-empty-search-success", "cases": 8},
]

transitions = [
    {"id": prefix + "workflow-dispatch-persists-before-exact-post-and-reuses-returned-run-without-second-submission", "cases": 1},
    {"id": prefix + "workflow-missing-dispatch-reply-waits-for-registration-without-resubmitting", "cases": 3},
    {"id": prefix + "workflow-registration-recovers-matching-run-before-reading-its-bound-completion", "cases": 1},
    {"id": prefix + "workflow-cancel-is-submitted-once-for-active-owned-run-and-never-dispatches-an-unstarted-run", "cases": 4},
    {"id": prefix + "workflow-rejected-and-uncertain-dispatch-failures-have-distinct-persisted-retry-state", "cases": 9},
    {"id": prefix + "workflow-invalid-dispatch-and-stored-ids-never-become-assigned-or-successful", "cases": 12},
    {"id": prefix + "workflow-completion-requires-exact-integer-id-operation-event-and-branch", "cases": 9},
    {"id": prefix + "workflow-unsuccessful-terminal-run-is-excluded-from-retry-or-returns-cancelled-without-success", "cases": 14},
]

reviews = {
    ("dashboard-base", "app/github_workflow.py", "workflow_request"): {
        "hashes": hashes,
        "reason": "Echte private Zugangstestdatei; feste Repositorygrenze, JSON/2MiB ±1, Status ohne Antwortleck und Verbindungsende ohne Retry.",
        "limits": ["HTTP-Verbindung ist kontrolliert; tatsächlicher GitHub-Dienst und Ausrollen sind eigene E2E-Nachweise."],
        "evidence": {"unit": transport},
    },
    ("dashboard-base", "app/github_workflow.py", "matching_retirement_run"): {
        "hashes": hashes,
        "reason": "Seitensuche und eigene Operation; fremde/fehlgeschlagene/typfalsche IDs sowie defekte Einträge ausschließen.",
        "limits": ["Providerseiten sind kontrolliert; reale API-Verfügbarkeit und konkurrierende GitHub-Registrierung bleiben E2E-Grenzen."],
        "evidence": {"unit": matching},
    },
    ("dashboard-base", "app/demo_workflow.py", "retirement_workflow"): {
        "hashes": hashes,
        "reason": "Vor POST speichern, unklaren Versand nicht doppeln, eigene Laufkennung prüfen und Fehler/Abbruch nicht grün melden.",
        "limits": [
            "Persistenz ist kontrollierte Zustandsgrenze; echte Datenbanksperren und Git-/Dateilöschung haben eigene Integrationsnachweise.",
            "Tatsächliche Providerausführung und folgende Vorschauentfernung werden durch diese Unit-Prüfungen nicht als erledigt ausgegeben.",
        ],
        "evidence": {"unit": transitions},
    },
}
