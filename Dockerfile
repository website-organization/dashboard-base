FROM node:22.22.1-bookworm-slim AS javascript
FROM javascript AS portal-assets
WORKDIR /web
COPY package.json .
RUN npm install --package-lock=false --no-audit --no-fund
COPY frontends/customer frontends/customer
COPY frontends/admin/generated frontends/admin/generated
COPY vite.portal.config.ts .
RUN npm run build:portal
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
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git openssh-client libstdc++6 poppler-utils \
    libgcrypt20 libgnutls30 libgmp10 libxml2 libssl3 zlib1g \
    && rm -rf /var/lib/apt/lists/*
COPY --from=banking /opt/banking /opt/banking
COPY --from=javascript /usr/local/bin/node /usr/local/bin/node
COPY --from=javascript /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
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
    && useradd --uid "${DASHBOARD_USER_ID}" --gid dashboard --create-home dashboard
COPY app app
COPY --from=portal-assets /web/dist/portal app/static/portal
COPY migrations migrations
COPY alembic.ini .
COPY gunicorn_conf.py .
USER dashboard
EXPOSE 5000
CMD ["gunicorn", "--config", "gunicorn_conf.py", "app:create_app()"]
