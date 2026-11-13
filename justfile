set positional-arguments

import 'justfiles/testing.just'

prepare-python:
    test -d .venv || python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

setup: prepare-python
    npm install --package-lock=false --no-audit --no-fund

lint-changed: prepare-website-tests
    .venv/bin/python scripts/lint_changed.py

dev-up: prepare-controller-tests prepare-website-tests
    docker compose -f compose.dev.yml up --build --wait -d

dev-down:
    docker compose -f compose.dev.yml down

dev-logs:
    docker compose -f compose.dev.yml logs --tail 100

vite-admin:
    npm run dev:admin

vite-freelancer:
    npm run dev:freelancer

build-frontends:
    npm run build:admin
    npm run build:freelancer
    npm run build:portal
    npm run build:order
    just build-mock-originals

build-mock-originals:
    node --import tsx scripts/build_mock_originals.ts

build-portal:
    npm run build:portal

build-mock-browser:
    npm run build:mock-browser

mock-browser-image: prepare-controller-tests prepare-website-tests
    docker build -t dashboard-mock-browser:local .

format-source *files:
    node_modules/.bin/prettier --write "$@"

format-python *files:
    .venv/bin/ruff format "$@"

dev-init:
    .venv/bin/python scripts/development.py initialize

database-up:
    .venv/bin/python scripts/development.py database-up

database-down:
    .venv/bin/python scripts/development.py database-down

migrate:
    .venv/bin/python scripts/environment.py .venv/bin/alembic upgrade head

check-migrations:
    .venv/bin/python scripts/environment.py .venv/bin/alembic check

run-python file *arguments:
    .venv/bin/python scripts/environment.py .venv/bin/python "$@"

run-container-python file *arguments:
    .venv/bin/python scripts/container_python.py "$@"

render-explainer action:
    .venv/bin/python scripts/render_explainer.py "$1"

gmail-authorize client destination:
    PYTHONPATH=. .venv/bin/python scripts/gmail_authorize.py "$1" "$2"

health:
    curl --fail --silent --show-error --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:5000/api/health

typecheck:
    node_modules/.bin/tsc --noEmit

check-html *files:
    node_modules/.bin/html-validate "$@"

inspect-pdf file:
    pdfinfo "$1"
    pdftotext "$1" -

render-pdf file prefix:
    pdftoppm -r 110 -png "$1" "$2"

generate-openapi:
    .venv/bin/python scripts/generate_openapi.py

check-generated:
    .venv/bin/python scripts/check_generated.py

verify-python:
    .venv/bin/python -c "import sys, flask, sqlalchemy, psycopg, argon2, cryptography; assert sys.prefix != sys.base_prefix; print(sys.prefix)"
    git check-ignore .venv/bin/python

prepare-agent-tools:
    .venv/bin/python scripts/prepare_agent_tools.py

manual-typescript file:
    node --import tsx "$1"

manual-node file *arguments:
    node "$@"

browser *arguments:
    playwright-cli "$@"

check-frontends:
    curl --fail --silent --show-error --output /dev/null http://127.0.0.1:5173/
    curl --fail --silent --show-error --output /dev/null http://127.0.0.1:5174/
    curl --fail --silent --show-error http://127.0.0.1:5173/api/health
    curl --fail --silent --show-error http://127.0.0.1:5174/api/health

build-images: prepare-controller-tests prepare-website-tests
    docker build -t dashboard-backend:local .
    docker build --build-arg FRONTEND=admin -f Dockerfile.frontend -t dashboard-admin:local .
    docker build --build-arg FRONTEND=freelancer -f Dockerfile.frontend -t dashboard-freelancer:local .

publish-images tag: prepare-controller-tests prepare-website-tests
    .venv/bin/python scripts/publish_images.py "$1"

update-deployment repository commit:
    .venv/bin/python scripts/update_images.py "$1" "$2"

check-workflows:
    .venv/bin/python scripts/check_workflows.py

check-devops repository:
    .venv/bin/python scripts/check_devops.py "$1"

check-static-nginx repository:
    .venv/bin/python scripts/check_static_nginx.py "$1"

build-order:
    npm run build:order

live-health:
    curl --fail --silent --show-error --write-out '%{http_code}\n' http://127.0.0.1:5001/health
