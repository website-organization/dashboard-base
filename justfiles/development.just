local-up: database-up dev-up
    .venv/bin/python scripts/local_frontends.py

vite-admin:
    npm run dev:admin

vite-freelancer:
    npm run dev:freelancer
