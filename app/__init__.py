import os
from datetime import timedelta

from flask import Flask, jsonify, request
from sqlalchemy import text
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.access import protect_request
from app.database import database
from app.mock_browser_settings import mock_browser_settings
from app.publisher_settings import publisher_settings
from app.route_registration import register_routes
from app.security import derive_key, load_master_key


def create_app(overrides=None):
    application = Flask(__name__)
    application.jinja_env.trim_blocks = True
    application.jinja_env.lstrip_blocks = True
    application.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        DASHBOARD_RELEASE=os.environ.get("DASHBOARD_RELEASE", "local"),
        MASTER_KEY=os.environ.get("MASTER_KEY"),
        MASTER_KEY_FILE=os.environ.get("MASTER_KEY_FILE"),
        INITIAL_ADMIN_BOOTSTRAP=os.environ.get("INITIAL_ADMIN_BOOTSTRAP") == "true",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "true") == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SOCK_SERVER_OPTIONS={"max_message_size": 1024},
        MAX_CONTENT_LENGTH=36 * 1024 * 1024,
        GMAIL_CREDENTIALS_FILE=os.environ.get("GMAIL_CREDENTIALS_FILE"),
        WEBSITE_FORM_SMTP_PASSWORD=os.environ.get("WEBSITE_FORM_SMTP_PASSWORD"),
        WEBSITE_FORM_SMTP_PASSWORD_FILE=os.environ.get("WEBSITE_FORM_SMTP_PASSWORD_FILE"),
        BANK_CONFIG_FILE=os.environ.get("BANK_CONFIG_FILE"),
        **mock_browser_settings(),
        AQBANKING_BINARY=os.environ.get("AQBANKING_BINARY", "/opt/banking/bin/aqbanking-cli"),
        BANK_TIMEOUT=int(os.environ.get("BANK_TIMEOUT", "90")),
        WEBSITE_RUNNER_DIRECTORY=os.environ.get("WEBSITE_RUNNER_DIRECTORY"),
        WEBSITE_STORAGE_DIRECTORY=os.environ.get("WEBSITE_STORAGE_DIRECTORY"),
        WEBSITE_PRODUCTION_STORAGE_DIRECTORY=os.environ.get("WEBSITE_PRODUCTION_STORAGE_DIRECTORY"),
        WEBSITE_ARTIFACT_EXPORT_DIRECTORY=os.environ.get("WEBSITE_ARTIFACT_EXPORT_DIRECTORY"),
        WEBSITE_PUBLISH_TIMEOUT=int(os.environ.get("WEBSITE_PUBLISH_TIMEOUT", "1800")),
        WEBSITE_PUBLIC_IPV4=os.environ.get("WEBSITE_PUBLIC_IPV4", "31.70.152.194").split(","),
        WEBSITE_PUBLIC_IPV6=os.environ.get("WEBSITE_PUBLIC_IPV6", "").split(",") if os.environ.get("WEBSITE_PUBLIC_IPV6") else [],
        WEBSITE_DNS_RESOLVERS=["1.1.1.1", "8.8.8.8"],
        WEBSITE_DEVOPS_REPOSITORY_URL="https://github.com/website-organization/bievjucs-websites-devops.git",
        WEBSITE_DOMAIN_STATUS_DIRECTORY=os.environ.get("WEBSITE_DOMAIN_STATUS_DIRECTORY"),
        WEBSITE_HOSTING_DIRECTORY=os.environ.get("WEBSITE_HOSTING_DIRECTORY"),
        WEBSITE_PREVIEW_METRICS_FILE=os.environ.get("WEBSITE_PREVIEW_METRICS_FILE"),
        WEBSITE_PREVIEW_METRICS_UID=int(os.environ.get("WEBSITE_PREVIEW_METRICS_UID", "0")),
        WEBSITE_DOMAIN_RECEIPT_UID=int(os.environ["WEBSITE_DOMAIN_RECEIPT_UID"]) if os.environ.get("WEBSITE_DOMAIN_RECEIPT_UID") else None,
        WEBSITE_REPOSITORY_URL=os.environ.get("WEBSITE_REPOSITORY_URL", "git@github.com:website-organization/bievjucs-websites.git"),
        WEBSITE_GIT_KEY_FILE=os.environ.get("WEBSITE_GIT_KEY_FILE"),
        WEBSITE_GIT_HOSTS_FILE=os.environ.get("WEBSITE_GIT_HOSTS_FILE"),
        WEBSITE_GIT_CREDENTIAL_FILE=os.environ.get("WEBSITE_GIT_CREDENTIAL_FILE"),
        **publisher_settings(),
        CODEX_BINARY=os.environ.get("CODEX_BINARY", "codex"),
        CODEX_HOME=os.environ.get("CODEX_HOME"),
        CODEX_TIMEOUT=int(os.environ.get("CODEX_TIMEOUT", "900")),
    )
    application.config.update(overrides or {})
    application.config["SQLALCHEMY_BINDS"] = {
        **application.config.get("SQLALCHEMY_BINDS", {}),
        "background_jobs": {
            **application.config.get("SQLALCHEMY_ENGINE_OPTIONS", {}),
            "url": application.config["SQLALCHEMY_DATABASE_URI"],
            "pool_size": 12,
            "max_overflow": 12,
            "pool_timeout": 5,
        },
        "job_checks": {
            **application.config.get("SQLALCHEMY_ENGINE_OPTIONS", {}),
            "url": application.config["SQLALCHEMY_DATABASE_URI"],
            "pool_size": 4,
            "max_overflow": 0,
            "pool_timeout": 5,
        },
    }
    master_key = load_master_key(application.config)
    application.config.update(
        SECRET_KEY=derive_key(master_key, "session-signing-v1"),
        PASSWORD_PEPPER=derive_key(master_key, "admin-password-pepper-v1"),
        FREELANCER_KEY=derive_key(master_key, "freelancer-aes-gcm-v1"),
        PREVIEW_PASSWORD_KEY=derive_key(master_key, "admin-preview-password-v1"),
        DOMAIN_DEPLOYMENT_KEY=derive_key(master_key, "domain-deployment-v1"),
    )
    if not application.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("DATABASE_URL fehlt")
    application.wsgi_app = ProxyFix(application.wsgi_app, x_for=1, x_proto=1, x_host=1)
    database.init_app(application)
    application.before_request(protect_request)
    register_routes(application)

    @application.errorhandler(HTTPException)
    def request_error(error):
        database.session.rollback()
        return jsonify(code=error.code, message=error.description), error.code

    @application.errorhandler(Exception)
    def internal_error(error):
        database.session.rollback()
        application.logger.error("Interner Fehler: %s", type(error).__name__)
        return jsonify(code=500, message="Interner Fehler"), 500

    @application.get("/api/health")
    def health():
        database.session.execute(text("SELECT 1"))
        return jsonify(status="ok")

    @application.after_request
    def response_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        form_pages = {"customer_pages", "customer_portal", "portal_api", "portal_review", "preview_login"}
        response.headers.setdefault("Referrer-Policy", "same-origin" if request.blueprint in form_pages else "no-referrer")
        return response

    return application
