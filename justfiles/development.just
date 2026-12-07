local-up: database-up dev-up
    .venv/bin/python scripts/local_frontends.py

vite-admin:
    npm run dev:admin

vite-freelancer:
    npm run dev:freelancer

prepare-website-template:
    npm install --prefix app/website_template --package-lock=false --no-audit --no-fund

check-website-template:
    app/website_template/node_modules/.bin/tsc --project app/website_template/tsconfig.json --noEmit
