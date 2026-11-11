unit-tests *identifiers: build-unit-frontend prepare-controller-tests
    .venv/bin/python -m scripts.unit_tests "$@"

test-inventory: prepare-controller-tests
    .venv/bin/python scripts/test_inventory.py
    .venv/bin/python -m scripts.unit_gap_report

build-unit-frontend:
    npm run build:unit

prepare-controller-tests:
    .venv/bin/python scripts/prepare_controller_tests.py

integration-tests *modules:
    .venv/bin/python -m scripts.integration_tests "$@"
