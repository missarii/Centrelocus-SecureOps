"""Versioned API blueprint registration."""
from flask import Blueprint

from app.modules.assessments.routes import bp as assessments_bp, jobs_bp, profiles_bp
from app.modules.assets.routes import bp as assets_bp
from app.modules.audit.routes import bp as audit_bp
from app.modules.authentication.routes import bp as auth_bp
from app.modules.compliance.routes import bp as compliance_bp
from app.modules.dashboard.routes import bp as dashboard_bp
from app.modules.incidents.routes import bp as incidents_bp
from app.modules.notifications.routes import bp as notifications_bp
from app.modules.remediation.routes import bp as remediation_bp
from app.modules.reports.routes import bp as reports_bp
from app.modules.settings.routes import bp as settings_bp
from app.modules.users.routes import bp as users_bp, roles_bp
from app.modules.vulnerabilities.routes import bp as vulnerabilities_bp


def register_api(app):
    """Create a fresh API blueprint for each application instance."""
    api_bp = Blueprint("api", __name__, url_prefix="/api/v1")
    for blueprint in (
        auth_bp, users_bp, roles_bp, assets_bp, vulnerabilities_bp, incidents_bp,
        assessments_bp, jobs_bp, profiles_bp, remediation_bp, notifications_bp,
        audit_bp, compliance_bp, reports_bp, dashboard_bp, settings_bp,
    ):
        api_bp.register_blueprint(blueprint)
    app.register_blueprint(api_bp)
