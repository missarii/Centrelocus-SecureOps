"""Centrelocus SecureOps Flask application factory."""
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify

from app.config.settings import get_config
from app.extensions import cors, db, migrate

load_dotenv()


def _configure_logging(app: Flask):
    formatter = logging.Formatter(
        '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}'
    )
    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    logger = logging.getLogger("secureops")
    logger.setLevel(logging.INFO)
    logger.handlers = [stream]
    log_dir = Path(app.instance_path) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(log_dir / "secureops.log", maxBytes=5_000_000, backupCount=5)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    app.logger.handlers = logger.handlers
    app.logger.setLevel(logging.INFO)


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    config_class = get_config(config_name)
    app.config.from_object(config_class)
    app.config["ENV_NAME"] = config_name or os.getenv("FLASK_ENV", "development")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)
    os.makedirs(app.config["REPORT_DIR"], exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
                  supports_credentials=False, allow_headers=["Content-Type", "Authorization", "X-Request-ID"])

    from app.common.middleware.request_context import register_request_context
    from app.common.exceptions.handlers import register_error_handlers

    register_request_context(app)
    register_error_handlers(app)
    _configure_logging(app)

    from app import models  # noqa: F401  (register metadata)
    from app.api import register_api

    register_api(app)

    @app.get("/healthz")
    def healthz():
        return jsonify({"status": "ok", "service": "secureops-api"})

    @app.get("/api/v1/health")
    def api_health():
        return jsonify({"success": True, "message": "SecureOps API is running", "data": {"version": "v1"}, "meta": None})

    @app.teardown_request
    def _teardown(exception=None):
        if exception is not None:
            db.session.rollback()

    _register_cli(app)
    return app


def _register_cli(app: Flask):
    import click

    @app.cli.command("sync-rbac")
    def sync_rbac_command():
        """Create or update roles, permissions and their mappings."""
        from app.common.permissions.catalog import sync_catalog
        sync_catalog()
        click.echo("RBAC catalog synchronized.")

    @app.cli.command("seed")
    @click.option("--reset", is_flag=True, help="Drop all tables and recreate them before seeding.")
    def seed_command(reset):
        """Load development sample data."""
        from app.seed import seed_data
        if reset:
            db.drop_all()
        db.create_all()
        result = seed_data()
        click.echo(result)

    @app.cli.command("create-db")
    def create_db():
        """Create tables without running migrations (development helper)."""
        db.create_all()
        click.echo("Tables created.")
