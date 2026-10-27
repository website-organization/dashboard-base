set positional-arguments

setup:
    test -d .venv || python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    npm install --package-lock=false --no-audit --no-fund

lint-changed:
    .venv/bin/python scripts/lint_changed.py

dev-up:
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

run-python file:
    .venv/bin/python scripts/environment.py .venv/bin/python "$1"

health:
    curl --fail --silent --show-error --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:5000/api/health

typecheck:
    node_modules/.bin/tsc --noEmit

generate-openapi:
    .venv/bin/python scripts/generate_openapi.py

check-generated:
    .venv/bin/python scripts/check_generated.py

verify-python:
    .venv/bin/python -c "import sys, flask, sqlalchemy, psycopg, argon2, cryptography; assert sys.prefix != sys.base_prefix; print(sys.prefix)"
    git check-ignore .venv/bin/python

manual-typescript file:
    node --import tsx "$1"

check-frontends:
    curl --fail --silent --show-error --output /dev/null http://127.0.0.1:5173/
    curl --fail --silent --show-error --output /dev/null http://127.0.0.1:5174/
    curl --fail --silent --show-error http://127.0.0.1:5173/api/health
    curl --fail --silent --show-error http://127.0.0.1:5174/api/health
