FROM python:3.13.8-slim-bookworm
WORKDIR /application
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --uid 10001 --create-home dashboard
COPY app app
COPY migrations migrations
COPY alembic.ini .
COPY gunicorn_conf.py .
USER dashboard
EXPOSE 5000
CMD ["gunicorn", "--config", "gunicorn_conf.py", "app:create_app()"]
