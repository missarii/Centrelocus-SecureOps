"""Permission catalog and default role -> permission mapping."""
from app.extensions import db
from app.modules.users.models import Permission, Role

PERMISSIONS = [
    ("users.read", "View employee accounts"),
    ("users.create", "Create employee accounts"),
    ("users.update", "Update employee accounts"),
    ("users.deactivate", "Activate or deactivate accounts"),
    ("roles.read", "View roles and permissions"),
    ("roles.manage", "Create roles and change role permissions"),
    ("assets.read", "View assets"),
    ("assets.create", "Register assets"),
    ("assets.update", "Update assets"),
    ("assets.delete", "Retire assets"),
    ("vulnerabilities.read", "View vulnerabilities"),
    ("vulnerabilities.create", "Create vulnerabilities"),
    ("vulnerabilities.update", "Update vulnerabilities"),
    ("vulnerabilities.assign", "Assign vulnerabilities"),
    ("vulnerabilities.remediate", "Submit remediation for vulnerabilities"),
    ("vulnerabilities.verify", "Verify and resolve vulnerabilities"),
    ("vulnerabilities.delete", "Delete vulnerabilities"),
    ("incidents.read", "View incidents"),
    ("incidents.create", "Create incidents"),
    ("incidents.update", "Update incidents"),
    ("incidents.assign", "Assign incidents"),
    ("incidents.comment", "Comment on incidents"),
    ("incidents.escalate", "Escalate incidents"),
    ("incidents.resolve", "Close incidents"),
    ("security_checks.read", "View assessments and jobs"),
    ("security_checks.create", "Create assessments"),
    ("security_checks.execute", "Execute assessments"),
    ("security_checks.schedule", "Schedule assessments"),
    ("security_checks.approve", "Approve disruptive assessments"),
    ("remediation.read", "View remediation tasks"),
    ("remediation.create", "Create remediation tasks"),
    ("remediation.update", "Update remediation tasks"),
    ("remediation.verify", "Approve or reject remediation"),
    ("notifications.read", "Read own notifications"),
    ("compliance.read", "View compliance controls and evidence"),
    ("compliance.manage", "Manage controls and evidence"),
    ("reports.read", "View reports"),
    ("reports.export", "Generate and download reports"),
    ("audit_logs.read", "Read audit logs"),
    ("audit_logs.export", "Export audit logs"),
    ("dashboard.read", "View security dashboard"),
    ("integrations.read", "View integrations"),
    ("integrations.manage", "Configure integrations"),
    ("system.settings.read", "View system settings"),
    ("system.settings.manage", "Manage system settings"),
]

_ANALYST = [
    "dashboard.read", "users.read", "assets.read", "assets.create", "assets.update",
    "vulnerabilities.read", "vulnerabilities.create", "vulnerabilities.update",
    "vulnerabilities.assign", "vulnerabilities.verify",
    "incidents.read", "incidents.create", "incidents.update", "incidents.assign",
    "incidents.comment", "incidents.escalate", "incidents.resolve",
    "security_checks.read", "security_checks.create", "security_checks.execute",
    "security_checks.schedule", "remediation.read", "remediation.create",
    "remediation.update", "remediation.verify", "notifications.read", "compliance.read",
    "reports.read", "reports.export", "integrations.read",
]

ROLE_PERMISSIONS = {
    "Super Admin": [p for p, _ in PERMISSIONS],
    "Security Admin": [
        "users.read", "users.create", "users.update", "users.deactivate",
        "roles.read", "assets.read", "assets.create", "assets.update", "assets.delete",
        "vulnerabilities.read", "vulnerabilities.create", "vulnerabilities.update",
        "vulnerabilities.assign", "vulnerabilities.verify", "vulnerabilities.delete",
        "incidents.read", "incidents.create", "incidents.update", "incidents.assign",
        "incidents.comment", "incidents.escalate", "incidents.resolve",
        "security_checks.read", "security_checks.create", "security_checks.execute",
        "security_checks.schedule", "security_checks.approve",
        "remediation.read", "remediation.create", "remediation.update", "remediation.verify",
        "notifications.read", "compliance.read", "compliance.manage", "reports.read",
        "reports.export", "audit_logs.read", "dashboard.read", "integrations.read",
        "integrations.manage", "system.settings.read", "system.settings.manage",
    ],
    "Security Analyst": _ANALYST,
    "Security Engineer": [
        "dashboard.read", "assets.read", "vulnerabilities.read", "vulnerabilities.remediate",
        "incidents.read", "incidents.update", "incidents.comment",
        "security_checks.read", "security_checks.execute", "remediation.read",
        "remediation.update", "notifications.read", "compliance.read", "reports.read",
    ],
    "Developer": [
        "dashboard.read", "assets.read", "vulnerabilities.read", "vulnerabilities.remediate",
        "incidents.read", "incidents.comment", "remediation.read", "remediation.update",
        "notifications.read", "reports.read",
    ],
    "Auditor": [
        "dashboard.read", "assets.read", "vulnerabilities.read", "incidents.read",
        "security_checks.read", "remediation.read", "compliance.read", "reports.read",
        "reports.export", "audit_logs.read", "audit_logs.export", "users.read", "notifications.read",
    ],
    "Management": [
        "dashboard.read", "assets.read", "vulnerabilities.read", "incidents.read",
        "security_checks.read", "remediation.read", "compliance.read", "reports.read",
        "notifications.read",
    ],
}

LEVELS = {"informational": 1, "low": 2, "medium": 3, "high": 4, "critical": 5}


def sync_catalog():
    """Idempotently create permissions, roles and role mappings."""
    for name, description in PERMISSIONS:
        if not Permission.query.filter_by(name=name).first():
            db.session.add(Permission(name=name, description=description))
    db.session.flush()
    perm_map = {p.name: p for p in Permission.query.all()}
    for role_name, perm_names in ROLE_PERMISSIONS.items():
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            role = Role(name=role_name, description=f"Default {role_name} role", is_system=True)
            db.session.add(role)
            db.session.flush()
        role.permissions = [perm_map[n] for n in perm_names if n in perm_map]
    db.session.commit()
