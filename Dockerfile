FROM node:22.22.1-bookworm-slim AS javascript
FROM javascript AS portal-assets
WORKDIR /web
COPY package.json .
RUN npm install --package-lock=false --no-audit --no-fund
COPY frontends/customer frontends/customer
COPY frontends/shared frontends/shared
COPY frontends/admin/generated frontends/admin/generated
COPY vite.portal.config.ts vite.order.config.ts ./
RUN npm run build:portal
RUN npm run build:order
COPY fixtures/mock-websites fixtures/mock-websites
COPY scripts/build_mock_originals.ts scripts/build_mock_originals.ts
RUN node --import tsx scripts/build_mock_originals.ts
COPY browser browser
COPY tsconfig.json tsconfig.mock-browser.json ./
RUN npm run build:mock-browser
COPY frontends/admin/hosting-format.ts frontends/admin/hosting-format.ts
COPY frontends/admin/job-format.ts frontends/admin/website-health.ts frontends/admin/website-deadline.ts frontends/admin/
COPY frontends/admin/payment-labels.ts frontends/admin/customer-stages.ts frontends/admin/
COPY frontends/shared/statistics-period.ts frontends/shared/statistics-period.ts
COPY frontends/admin/table-state.ts frontends/admin/table-state.ts
COPY frontends/shared/elements.ts frontends/shared/elements.ts
COPY unit unit
COPY .test-assets/websites/scripts/site-scope.ts .test-assets/websites/scripts/site-scope.ts
COPY vite.unit.config.ts .
RUN npm run build:unit
FROM python:3.13.8-slim-bookworm AS banking
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config gettext patch \
    libgcrypt20-dev libgnutls28-dev libgmp-dev libxml2-dev libssl-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*
COPY banking-tools.json .
COPY scripts/prepare_banking_tools.py scripts/prepare_banking_tools.py
COPY patches patches
RUN python scripts/prepare_banking_tools.py /opt/banking
FROM python:3.13.8-slim-bookworm
WORKDIR /application
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git openssh-client libstdc++6 poppler-utils tini \
    libgcrypt20 libgnutls30 libgmp10 libxml2 libssl3 zlib1g ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY --from=banking /opt/banking /opt/banking
COPY --from=javascript /usr/local/bin/node /usr/local/bin/node
COPY --from=javascript /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
COPY --from=portal-assets /web/node_modules/playwright node_modules/playwright
COPY --from=portal-assets /web/node_modules/playwright-core node_modules/playwright-core
ENV PLAYWRIGHT_BROWSERS_PATH="/opt/mock-browser"
RUN node node_modules/playwright/cli.js install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH="/opt/banking/bin:/opt/runner/bin:/opt/venv/bin:${PATH}"
ENV LD_LIBRARY_PATH="/opt/banking/lib"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/prepare_agent_tools.py scripts/prepare_agent_tools.py
COPY runner-tools.json .
RUN python scripts/prepare_agent_tools.py /opt/runner
ARG DASHBOARD_USER_ID=10001
ARG DASHBOARD_GROUP_ID=10001
RUN groupadd --gid "${DASHBOARD_GROUP_ID}" dashboard \
    && useradd --uid "${DASHBOARD_USER_ID}" --gid dashboard --create-home dashboard \
    && useradd --uid 10002 --gid dashboard --no-create-home mock-browser \
    && install -d -m 0700 -o dashboard -g dashboard \
        /var/lib/website-runner/workspaces /var/lib/website-previews /home/dashboard/.codex
ARG DASHBOARD_RELEASE=local
ENV DASHBOARD_RELEASE="${DASHBOARD_RELEASE}"
COPY package.json .
COPY app app
COPY integration integration
COPY .test-assets/controller controller-test-source
COPY .test-assets/websites website-test-source
COPY --from=portal-assets /web/dist/portal app/static/portal
COPY --from=portal-assets /web/dist/order app/static/order
COPY --from=portal-assets /web/dist/mock-originals app/static/mock-originals
COPY --from=portal-assets /web/dist/mock-browser/browser browser
COPY --from=portal-assets /web/dist/units unit-assets
COPY migrations migrations
COPY alembic.ini .
COPY gunicorn_conf.py .
COPY scripts/local_runtime_health.py scripts/local_runtime_health.py
COPY scripts/delete_generation_release.py scripts/delete_generation_release.py
USER dashboard
EXPOSE 5000 5001 5002
CMD ["python", "-m", "app.serve"]
