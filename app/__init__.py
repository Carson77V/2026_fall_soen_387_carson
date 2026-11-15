"""Flask application factory and top-level routes."""

from pathlib import Path

from flask import Flask, jsonify, render_template, send_from_directory
from flask_jwt_extended import get_jwt

from config import Config
from .extensions import bcrypt, db, jwt, limiter, migrate


def create_app():
    """Configure extensions, routes, and commands for a Flask application."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)

    # Import here to keep blueprint modules from running before extensions exist.
    from .routes.admin import admin_bp
    from .routes.auth import auth_bp
    from .routes.reservations import reservations_bp
    from .routes.tee_times import tee_times_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(tee_times_bp)
    app.register_blueprint(reservations_bp)
    app.register_blueprint(admin_bp)

    @app.get("/")
    def index():
        """Render the lightweight booking interface."""
        return render_template("index.html")

    @app.get("/health")
    def health():
        """Provide a simple liveness response for deployment checks."""
        return jsonify(status="healthy")

    @app.get("/docs")
    def docs():
        """Render the interactive API documentation page."""
        return render_template("docs.html")

    @app.get("/openapi.yaml")
    def spec():
        """Serve the OpenAPI document stored in the project root."""
        return send_from_directory(Path(app.root_path).parent, "openapi.yaml")

    from .cli import register_commands

    register_commands(app)
    return app


def current_role():
    """Return the role claim from the current JWT."""
    return get_jwt().get("role")
