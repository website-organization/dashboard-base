unit-tests *identifiers: build-unit-frontend prepare-controller-tests prepare-website-tests
    .venv/bin/python -m scripts.unit_tests "$@"

test-inventory: prepare-controller-tests prepare-website-tests
    .venv/bin/python scripts/test_inventory.py
    .venv/bin/python -m scripts.unit_gap_report

build-unit-frontend: prepare-website-tests
    npm run build:unit

prepare-controller-tests:
    .venv/bin/python scripts/prepare_controller_tests.py

prepare-website-tests:
    .venv/bin/python scripts/prepare_website_tests.py

integration-tests *modules:
    .venv/bin/python -m scripts.integration_tests "$@"

process-integration-tests *modules: prepare-controller-tests prepare-website-tests
    .venv/bin/python -m scripts.process_integration_tests "$@"

media-integration-tests:
    .venv/bin/python -m scripts.media_integration_tests

install-media-test-tools:
    sudo apt-get update
    sudo apt-get install -y --no-install-recommends ffmpeg poppler-utils

prepare-local-previews:
    .venv/bin/python scripts/local_preview_tls.py

mobile-integration: build-mock-browser
    docker compose -f compose.dev.yml run --rm --no-deps -T --user dashboard \
        -v "$PWD/dist/mock-browser/browser:/application/browser:ro" \
        -v "$PWD/app:/application/app:ro" -v "$PWD/integration:/application/integration:ro" \
        --entrypoint sh flask -ec 'TEST_DATABASE_URL="$DATABASE_URL" exec python -m unittest -v "$@"' \
        tests integration.mobile_preview integration.mobile_button_input
