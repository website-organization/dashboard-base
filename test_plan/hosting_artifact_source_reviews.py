prefix = "hosting-actual-"
reviews = {
    ("dashboard-base", "app/hosting_allocation.py", "publication_bytes"): {
        "hashes": {
            "app/hosting_allocation.py": "becb88bfe5873c9292dbafa3996d4413247f30bc66e0457a4f7459409862e228",
            "app/test_cases/hosting_artifacts.py": "303c9f34561d446c4e6eda9aecca8af36a8338605a0d24205894dc3c8a7885de",
            "app/unit_groups.py": "47c4741473189c0b911c54095271ae7bf91eab1b02719266633e51647d9b140a",
        },
        "reason": "Tatsächliche Dateien und Links, sparse256MiB±1,10000Einträge einschließlich Verzeichnisse und verschwundenes Paket statt Größe0.",
        "limits": [
            "Versions- und Speicherortnachweis sind kontrollierte Grenzen.",
            "Reservierungen und Veröffentlichung bleiben eigenständige Integrations- und E2E-Prüfungen.",
        ],
        "evidence": {
            "unit": [
                {"id": prefix + "missing-or-emptied-release-is-unavailable-instead-of-zero-sized-publication", "cases": 2},
                {"id": prefix + "file-size-has-exact-256-megabyte-limit-with-one-byte-on-each-side", "cases": 3},
                {"id": prefix + "entry-count-has-exact-ten-thousand-limit-including-files-and-directories", "cases": 1},
                {"id": prefix + "file-and-directory-links-are-rejected-without-reading-external-content", "cases": 2},
                {"id": prefix + "nested-regular-files-are-summed-without-counting-directory-bytes-or-modifying-content", "cases": 1},
                {"id": prefix + "disappeared-release-maps-to-artifact-unavailable-before-any-reservation-or-database-access", "cases": 1},
            ]
        },
    },
}
