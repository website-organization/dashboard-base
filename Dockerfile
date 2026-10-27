FROM node:22.22.1-bookworm-slim AS javascript
FROM python:3.13.8-slim-bookworm
WORKDIR /application
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git openssh-client libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=javascript /usr/local/bin/node /usr/local/bin/node
COPY --from=javascript /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
RUN python -m venv /opt/venv
ENV PATH="/opt/runner/bin:/opt/venv/bin:${PATH}"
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
COPY migrations migrations
COPY alembic.ini .
COPY gunicorn_conf.py .
USER dashboard
EXPOSE 5000
CMD ["gunicorn", "--config", "gunicorn_conf.py", "app:create_app()"]
