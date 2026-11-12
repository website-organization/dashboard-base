access_hashes = {
    "app/access.py": "4aec4706368e175377b25b2ffab987f64dc554b53b6ed99a96184c2c25175c23",
    "app/test_cases/access_boundaries.py": "a5a0368584d56e595e02f6f8eaf229c698a4add0b50c699c1051f8c4c2d3b060",
}
portal_hashes = {
    "app/portal_access.py": "70cdbd66dd7a586f5461a7272b9dd3090b425b48289f2a9d086a8ffc82a0babc",
    "app/test_cases/access_boundaries.py": "a5a0368584d56e595e02f6f8eaf229c698a4add0b50c699c1051f8c4c2d3b060",
}

reviews = {
    ("dashboard-base", "app/access.py", "protect_request"): {
        "hashes": access_hashes,
        "reason": "Methoden, Origin mit Schema/Host/Port, gültige/fehlende/nicht-ASCII-CSRF-Werte und beide Portal-Ausnahmen mit Originpflicht.",
        "limits": ["Realer Flask-Anfragekontext; persistente Benutzerrollen und Mandantentrennung werden separat über echte API-Routen geprüft."],
        "evidence": {
            "unit": [
                {"id": "access-safe-methods-and-anonymous-login", "cases": 3},
                {"id": "access-origin-requires-exact-scheme-host-and-port", "cases": 7},
                {"id": "access-authenticated-csrf-invalid-and-non-ascii", "cases": 6},
                {"id": "access-authenticated-session-requires-nonempty-csrf", "cases": 4},
                {"id": "access-customer-form-has-own-csrf-and-still-checks-origin", "cases": 2},
            ]
        },
    },
    ("dashboard-base", "app/requests.py", "json_body"): {
        "hashes": {
            "app/requests.py": "0afad08b61ebbec9555bd4a6350984310b583104b04581a800ce1997b076ab59",
            "app/test_cases/access_boundaries.py": "a5a0368584d56e595e02f6f8eaf229c698a4add0b50c699c1051f8c4c2d3b060",
        },
        "reason": "Flask-JSON-Parser, Nichtobjekte, zusätzliche Felder, erlaubte/leere Objekte sowie fehlerhafte JSON- und Content-Type-Anfragen.",
        "limits": ["Prüft JSON-Container und erlaubte Schlüssel; Pflichtfelder und Werttypen gehören zu den jeweiligen Endpunktvalidatoren."],
        "evidence": {"unit": [{"id": "access-json-body-container-and-unknown-fields", "cases": 7}]},
    },
    ("dashboard-base", "app/portal_access.py", "portal_csrf"): {
        "hashes": portal_hashes,
        "reason": "Token wird im tatsächlichen Flask-Sitzungskontext erzeugt, bei wiederholtem Abruf bewahrt und mit Mindestlänge geprüft.",
        "limits": ["Prüft Sitzungsbindung; die kryptografische Qualität des unveränderten secrets-Moduls ist keine eigene Geschäftslogik."],
        "evidence": {"unit": [{"id": "access-portal-token-stable-in-session-and-header-or-form", "cases": 7}]},
    },
    ("dashboard-base", "app/portal_access.py", "verify_portal_csrf"): {
        "hashes": portal_hashes,
        "reason": "Header und Formular akzeptieren nur denselben Sitzungstoken; falsche, leere, Unicode- und abgelaufene Sitzungswerte scheitern.",
        "limits": ["Flask liefert Header-/Formularstrings; dauerhafte Kundenidentität und HTTP-Portalabläufe sind separate Integrationsnachweise."],
        "evidence": {"unit": [{"id": "access-portal-token-stable-in-session-and-header-or-form", "cases": 7}]},
    },
    ("dashboard-base", "app/access.py", "require_role.decorate.secured"): {
        "hashes": {
            "app/access.py": "4aec4706368e175377b25b2ffab987f64dc554b53b6ed99a96184c2c25175c23",
            "integration/access.py": "ad9a56fed04f0ce43d18d2f3e37559de5c5adc6d50610ba1f1fbfd8dd5111123",
            "integration/authentication.py": "7b53030819d4ec2a0696c047794988f89ecddc6b2c8d28272db5f08f9afc994c",
        },
        "reason": "Tatsächliche Rollen/Benutzer in isoliertem PostgreSQL, echte Login-/Logout-Routen, fehlende Anmeldung und gesperrter Teststart.",
        "limits": ["Belegt die gemeinsame Rollenregel; die korrekte Rollen-/Mandantenzuordnung jedes Geschäftsendpunkts ist separat zu prüfen."],
        "evidence": {
            "integration": [
                {"id": "integration.access.ActualAccessCases.test_actual_admin_and_freelancer_route_roles", "cases": 1},
                {"id": "integration.access.ActualAccessCases.test_actual_mutation_denied_before_job_creation", "cases": 4},
                {
                    "id": (
                        "integration.authentication.ActualAuthenticationCases."
                        "test_actual_login_logout_rotates_csrf_and_preserves_credentials_without_leaking_passwords"
                    ),
                    "cases": 2,
                },
            ]
        },
    },
}
