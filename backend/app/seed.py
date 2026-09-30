"""Development sample data. Never use these credentials in production."""
import hashlib
import random
from datetime import datetime, timedelta
from pathlib import Path

from flask import current_app

from app.common.permissions.catalog import sync_catalog
from app.common.utilities.audit import write_audit
from app.common.utilities.domain import next_reference, representative_cvss, sla_due_date
from app.common.utilities.security import hash_password
from app.extensions import db
from app.modules.assessments.models import Assessment, AssessmentJob, AssessmentProfile, AssessmentResult
from app.modules.assets.models import Asset, AssetRelationship
from app.modules.audit.models import AuditLog
from app.modules.authentication.models import RefreshToken  # noqa: F401
from app.modules.compliance.models import (
    ComplianceAssessment, ComplianceControl, ComplianceEvidence, ComplianceFramework,
)
from app.modules.incidents.models import (
    Incident, IncidentComment, IncidentTimeline,
)
from app.modules.notifications.models import Notification, NotificationPreference
from app.modules.remediation.models import RemediationComment, RemediationTask
from app.modules.settings.models import Integration, SecurityPolicy
from app.modules.users.models import Role, User
from app.modules.vulnerabilities.models import Vulnerability, VulnerabilityEvidence

PASSWORD = "SecureOps!2026"
random.seed(42)

# Demonstration data covers July 2026 to December 2026.
SEED_START = datetime(2026, 7, 1, 8, 0)
SEED_END = datetime(2026, 12, 20, 17, 0)
_LARGEST_OFFSET_DAYS = 60.0


def _days_ago(days: float, hours: float = 0):
    """Place a seeded timestamp between July 2026 and December 2026.

    Offsets used by the seed (0-60 days) are spread linearly over the window,
    so large offsets land near July 2026 and small offsets near December 2026.
    """
    span_seconds = (SEED_END - SEED_START).total_seconds()
    ratio = min(max(days / _LARGEST_OFFSET_DAYS, 0.0), 1.0)
    return SEED_END - timedelta(seconds=span_seconds * ratio, hours=hours)


def _fingerprint(asset_id, title, component=""):
    raw = f"{asset_id or ''}|manual|{title}|{component}".lower()
    return hashlib.sha256(raw.encode()).hexdigest()


def seed_data() -> str:
    if User.query.count() > 0:
        return "Seed skipped: data already exists. Run 'flask seed --reset' to rebuild."

    sync_catalog()
    roles = {r.name: r for r in Role.query.all()}
    users = {
        "admin": _user("superadmin@centrelocus.com", "Amara Okafor", "Executive", "Chief Information Security Officer", roles["Super Admin"]),
        "security_admin": _user("security.admin@centrelocus.com", "Daniel Mensah", "Security", "Security Operations Lead", roles["Security Admin"]),
        "analyst": _user("analyst@centrelocus.com", "Priya Raman", "Security", "Security Analyst", roles["Security Analyst"]),
        "engineer": _user("engineer@centrelocus.com", "Tunde Adeyemi", "Platform Engineering", "Senior Platform Engineer", roles["Security Engineer"]),
        "developer": _user("developer@centrelocus.com", "Lena Fischer", "Product Engineering", "Software Engineer", roles["Developer"]),
        "auditor": _user("auditor@centrelocus.com", "Grace Mwangi", "Risk & Compliance", "Internal Auditor", roles["Auditor"]),
        "management": _user("management@centrelocus.com", "Victor Salazar", "Leadership", "VP Engineering", roles["Management"]),
    }
    for user in users.values():
        db.session.add(NotificationPreference(user_id=user.id, email=False, min_severity="medium"))
        user.last_login_at = _days_ago(random.randint(0, 3), random.randint(0, 12))
    db.session.commit()

    assets = _seed_assets(users)
    profiles = _seed_profiles()
    _seed_assessments(assets, profiles, users)
    vulnerabilities = _seed_vulnerabilities(assets, users)
    _seed_remediation(vulnerabilities, users)
    _seed_incidents(assets, users)
    _seed_compliance(users)
    _seed_notifications(users)
    _seed_policies(users)
    _seed_integrations()
    _seed_audit_history(users, assets)
    _seed_evidence_files()
    db.session.commit()
    return "Seed complete. Sign in as superadmin@centrelocus.com with password SecureOps!2026"


def _user(email, name, department, title, role) -> User:
    user = User(
        email=email, full_name=name, department=department, job_title=title,
        password_hash=hash_password(PASSWORD), is_active=True,
        created_at=_days_ago(58),
    )
    user.roles = [role]
    db.session.add(user)
    db.session.flush()
    return user


def _seed_assets(users) -> dict:
    data = [
        ("Atlas CRM", "web_application", "Atlas", "production", "critical",
         "Customer relationship platform used by sales and support.", "https://atlas.centrelocus.test",
         "Laravel 11, Vue 3, MySQL", True, "https://github.com/centrelocus/atlas-crm"),
        ("Atlas Public API", "rest_api", "Atlas", "production", "high",
         "Partner API for account and order data.", "https://api.atlas.centrelocus.test",
         "Flask, PostgreSQL", True, "https://github.com/centrelocus/atlas-api"),
        ("Nova Portal", "web_application", "Nova", "production", "high",
         "Customer self-service portal.", "https://nova.centrelocus.test",
         "Vue 3, Node.js", True, "https://github.com/centrelocus/nova-portal"),
        ("Nova Mobile", "mobile_application", "Nova", "production", "medium",
         "iOS and Android client for Nova.", "", "React Native", False, ""),
        ("Orion Billing", "backend_service", "Orion", "production", "critical",
         "Billing, invoicing and payment orchestration.", "https://billing.centrelocus.test",
         "Python, Django, PostgreSQL", True, "https://github.com/centrelocus/orion-billing"),
        ("Shared PostgreSQL Cluster", "database", "Platform", "production", "high",
         "Managed PostgreSQL cluster for product data.", "", "PostgreSQL 16", False, ""),
        ("Identity Service", "backend_service", "Platform", "production", "critical",
         "Central authentication and token issuance.", "https://auth.centrelocus.test",
         "Go, Redis", True, "https://github.com/centrelocus/identity"),
        ("Marketing Site", "web_application", "Brand", "staging", "low",
         "Public marketing website and CMS.", "https://staging.centrelocus.test",
         "Astro, Tailwind", True, "https://github.com/centrelocus/marketing"),
        ("Container Registry", "container", "Platform", "production", "medium",
         "Internal OCI image registry.", "", "Harbor", False, ""),
        ("Legacy Reporting", "server", "Data", "development", "low",
         "Legacy reporting host being retired.", "", "Ubuntu 22.04", False, ""),
    ]
    assets = {}
    owner_cycle = [users["engineer"], users["developer"], users["security_admin"]]
    for index, (name, asset_type, application, environment, criticality, description,
                base_url, stack, authorized, repo) in enumerate(data):
        asset = Asset(
            asset_code=f"AST-2026-{1000 + index}",
            name=name, asset_type=asset_type, application=application, environment=environment,
            criticality=criticality, description=description, base_url=base_url,
            technology_stack=stack, repository_url=repo, scan_authorized=authorized,
            cloud_provider="AWS" if environment != "development" else "On-premises",
            business_impact="Revenue-critical" if criticality == "critical" else "Operational",
            owner_id=owner_cycle[index % len(owner_cycle)].id,
            last_assessed_at=_days_ago(random.randint(1, 20)) if authorized else None,
            security_status=random.choice(["attention", "at_risk"]),
            extra={"api_probe_path": "/api/v1/auth/me"} if asset_type == "rest_api" else None,
            created_by=users["security_admin"].id,
            created_at=_days_ago(57),
        )
        db.session.add(asset)
        db.session.flush()
        assets[name] = asset
    relationships = [
        ("Atlas Public API", "Atlas CRM", "depends_on"),
        ("Atlas CRM", "Shared PostgreSQL Cluster", "uses"),
        ("Orion Billing", "Shared PostgreSQL Cluster", "uses"),
        ("Nova Portal", "Identity Service", "authenticates_with"),
        ("Atlas CRM", "Identity Service", "authenticates_with"),
        ("Container Registry", "Identity Service", "authenticates_with"),
    ]
    for source, target, kind in relationships:
        db.session.add(AssetRelationship(
            source_asset_id=assets[source].id, target_asset_id=assets[target].id,
            relationship_type=kind, description=f"{source} {kind.replace('_', ' ')} {target}",
        ))
    db.session.commit()
    return assets


def _seed_profiles():
    definitions = [
        ("Baseline web and API", "Safe headers, TLS and API authentication checks.", ["web_security", "api_security", "ssl_tls"]),
        ("Infrastructure configuration", "Cloud configuration and exposed-file checks.", ["infrastructure", "configuration"]),
        ("Full safe baseline", "All non-destructive checks for a production asset.", ["web_security", "api_security", "ssl_tls", "configuration", "dependency_security"]),
    ]
    profiles = {}
    for name, description, categories in definitions:
        profile = AssessmentProfile(name=name, description=description, categories=categories,
                                    safe_mode=True, is_system=True)
        db.session.add(profile)
        profiles[name] = profile
    db.session.commit()
    return profiles


def _seed_assessments(assets, profiles, users):
    definitions = [
        ("Atlas production baseline", "Atlas CRM", "Baseline web and API", "weekly"),
        ("Atlas API security review", "Atlas Public API", "Baseline web and API", "daily"),
        ("Identity service hardening", "Identity Service", "Infrastructure configuration", "monthly"),
        ("Nova portal baseline", "Nova Portal", "Full safe baseline", "cron"),
    ]
    jobs = []
    for index, (name, asset_name, profile_name, schedule) in enumerate(definitions):
        asset = assets[asset_name]
        assessment = Assessment(
            name=name, asset_id=asset.id, profile_id=profiles[profile_name].id,
            categories=profiles[profile_name].categories, schedule_type=schedule,
            cron_expression="0 2 * * 1" if schedule == "cron" else None,
            next_run_at=SEED_END + timedelta(days=index + 1),
            requires_approval=False, created_by=users["analyst"].id,
            last_run_at=_days_ago(index + 1),
        )
        db.session.add(assessment)
        db.session.flush()
        for run in range(2):
            job = AssessmentJob(
                assessment_id=assessment.id, asset_id=asset.id, status="completed",
                trigger="schedule" if run else "manual", requested_by=users["analyst"].id,
                started_at=_days_ago(index + 3 + run * 6, 1), finished_at=_days_ago(index + 3 + run * 6),
                summary={"checks": 7, "passed": 5, "failed": 2, "error": 0, "skipped": 0,
                         "findings_created": 2 if run == 0 else 1, "findings_updated": 0, "duration_ms": 2140},
                findings_created=2 if run == 0 else 1,
            )
            db.session.add(job)
            db.session.flush()
            for check_key, title, status, severity, category in [
                ("http.header.content-security-policy", "Content-Security-Policy header missing", "failed", "medium", "web_security"),
                ("http.header.strict-transport-security", "HSTS header missing", "failed", "medium", "web_security"),
                ("http.https.enforced", "HTTPS is used", "passed", None, "web_security"),
                ("tls.valid", "Certificate is valid", "passed", None, "ssl_tls"),
                ("api.auth.enforced", "API rejects unauthenticated requests", "passed", None, "api_security"),
            ]:
                db.session.add(AssessmentResult(
                    job_id=job.id, check_key=check_key, check_name=title, category=category,
                    status=status, severity=severity,
                    title=title if status == "failed" else "Check passed",
                    description="Sample result created by the development seed." if status == "failed" else "",
                    evidence={"source": "seed"}, duration_ms=random.randint(20, 300),
                ))
            jobs.append(job)
    db.session.commit()
    return jobs


def _seed_vulnerabilities(assets, users) -> list[Vulnerability]:
    definitions = [
        ("Missing Content-Security-Policy header", "Atlas CRM", "web_security", "medium", 5.3, None, "assigned", 12, False),
        ("Outdated axios dependency with prototype pollution", "Nova Portal", "dependency_security", "high", 7.5, "CVE-2026-27152", "in_progress", 20, True),
        ("Public access block disabled on evidence bucket", "Container Registry", "infrastructure", "critical", 9.8, None, "open", 4, True),
        ("Session cookie missing Secure attribute", "Atlas CRM", "authentication", "medium", 4.8, None, "pending_verification", 26, False),
        ("Exposed .env file in web root", "Marketing Site", "configuration", "critical", 9.1, None, "resolved", 35, False),
        ("Verbose SQL error messages returned to clients", "Orion Billing", "sql_injection", "high", 7.2, None, "validated", 9, False),
        ("TLS 1.0 still enabled on load balancer", "Atlas Public API", "tls_ssl", "medium", 5.9, None, "assigned", 16, True),
        ("Container image runs as root", "Container Registry", "container_security", "medium", 6.1, None, "open", 6, False),
        ("No rate limit on password reset endpoint", "Identity Service", "broken_access_control", "high", 7.7, None, "in_progress", 13, False),
        ("Reflected cross-site scripting in search parameter", "Nova Portal", "xss", "high", 8.1, None, "resolved", 28, False),
        ("Overly permissive S3 bucket policy", "Atlas Public API", "cloud_configuration", "high", 8.4, None, "open", 3, True),
        ("Django debug mode enabled in staging", "Orion Billing", "security_misconfiguration", "medium", 5.3, None, "false_positive", 40, False),
        ("Outdated OpenSSL package", "Legacy Reporting", "outdated_package", "low", 3.7, None, "open", 50, False),
        ("Missing authorization on invoice export", "Orion Billing", "broken_access_control", "critical", 9.4, None, "resolved", 22, False),
        ("Database allows connections from any host", "Shared PostgreSQL Cluster", "database_security", "high", 7.9, None, "open", 8, True),
        ("API key committed to repository", "Atlas Public API", "exposed_secret", "critical", 9.6, None, "resolved", 18, False),
        ("Missing HSTS header", "Atlas CRM", "web_security", "low", 3.1, None, "open", 45, False),
        ("Server version disclosed in response headers", "Marketing Site", "security_misconfiguration", "informational", 0.0, None, "accepted_risk", 60, False),
    ]
    vulns = []
    for index, (title, asset_name, category, severity, cvss, cve, status, days_ago, overdue) in enumerate(definitions):
        asset = assets[asset_name]
        first = _days_ago(days_ago)
        due = first + timedelta(days={"critical": 7, "high": 14, "medium": 30, "low": 90, "informational": 180}[severity])
        vuln = Vulnerability(
            reference=f"VULN-2026-{2000 + index}",
            title=title, description=f"Security weakness detected in {asset.name}. {title}.",
            category=category, cve_id=cve, cvss_score=cvss, cvss_version="3.1", severity=severity,
            affected_asset_id=asset.id, affected_component=f"{asset.name} application",
            detection_source="assessment:Atlas production baseline" if index % 3 == 0 else "manual",
            remediation_recommendation="Apply the vendor fix, harden the configuration and verify with a repeat assessment.",
            status=status,
            assigned_to=users["developer"].id if status in ("assigned", "in_progress", "pending_verification", "resolved") else None,
            first_detected_at=first, last_detected_at=_days_ago(max(days_ago - 2, 0)),
            due_date=due if not overdue else _days_ago(2),
            resolved_at=first + timedelta(days=4) if status == "resolved" else None,
            fingerprint=_fingerprint(asset.id, title),
            validation_notes="Validated against the affected component." if status != "open" else "",
            false_positive_reason="Staging-only setting with no production impact." if status == "false_positive" else "",
            created_by=users["analyst"].id,
            created_at=first,
        )
        if status == "resolved":
            vuln.resolved_at = first + timedelta(days=min(5, max(1, (due - first).days - 1)))
            vuln.verified_at = vuln.resolved_at
            vuln.verified_by = users["analyst"].id
        if status == "accepted_risk":
            vuln.validation_notes = "Accepted by the CISO. Compensating control reviewed."
        db.session.add(vuln)
        db.session.flush()
        db.session.add(VulnerabilityEvidence(
            vulnerability_id=vuln.id, kind="scanner_output",
            content=f"Observed on {asset.name}: {title}. Evidence captured during validation.",
            created_by=users["analyst"].id,
        ))
        vulns.append(vuln)
    db.session.commit()
    return vulns


def _seed_remediation(vulns, users):
    tasks = []
    for index, vuln in enumerate(vulns[:10]):
        status_map = {"open": "open", "validated": "assigned", "assigned": "in_progress",
                      "in_progress": "in_progress", "pending_verification": "pending_verification",
                      "resolved": "completed", "false_positive": "rejected", "accepted_risk": "open"}
        task = RemediationTask(
            reference=f"TASK-2026-{3000 + index}",
            vulnerability_id=vuln.id,
            title=f"Remediate: {vuln.title}"[:255],
            description=vuln.remediation_recommendation,
            assigned_to=vuln.assigned_to or users["engineer"].id,
            status=status_map.get(vuln.status, "open"),
            priority=vuln.severity,
            due_date=vuln.due_date,
            created_by=users["analyst"].id,
            started_at=_days_ago(4) if vuln.status in ("in_progress", "pending_verification", "resolved") else None,
            submitted_at=_days_ago(2) if vuln.status == "pending_verification" else None,
            completed_at=vuln.resolved_at,
            created_at=vuln.first_detected_at,
            implementation_evidence="Updated the dependency and deployed to production." if vuln.status in ("pending_verification", "resolved") else "",
        )
        db.session.add(task)
        db.session.flush()
        db.session.add(RemediationComment(
            task_id=task.id, author_id=users["developer"].id,
            body="Fix is in review with the owning team. ETA this sprint.",
        ))
        tasks.append(task)
    db.session.commit()
    return tasks


def _seed_incidents(assets, users):
    definitions = [
        ("Multiple failed logins from a single IP", "suspicious_login", "high", "p2", "Atlas CRM", "investigating", 1.5),
        ("Customer reported cross-account data access", "data_exposure", "critical", "p1", "Atlas Public API", "contained", 3),
        ("Unexpected admin account created", "unauthorized_access", "critical", "p1", "Identity Service", "closed", 9),
        ("Malware alert on build runner", "malware", "high", "p2", "Container Registry", "eradicating", 2),
        ("Burst of API requests from partner key", "api_abuse", "medium", "p3", "Nova Portal", "triaged", 0.3),
        ("Suspicious outbound traffic from reporting host", "suspicious_network", "medium", "p3", "Legacy Reporting", "recovering", 6),
        ("Third-party alert: leaked credential", "third_party_alert", "high", "p2", "Orion Billing", "closed", 15),
        ("Security policy exception not approved", "policy_violation", "low", "p4", "Marketing Site", "closed", 21),
    ]
    for index, (title, category, severity, priority, asset_name, status, days) in enumerate(definitions):
        asset = assets[asset_name]
        created = _days_ago(days)
        incident = Incident(
            reference=f"INC-2026-{4000 + index}",
            title=title, description=f"{title}. Detected by {random.choice(['SIEM correlation', 'employee report', 'cloud guardrail', 'EDR alert'])}.",
            category=category, severity=severity, priority=priority, affected_asset_id=asset.id,
            detection_source=random.choice(["siem", "employee_report", "cloud_guardrail", "edr"]),
            reported_by=users["analyst"].id, assigned_analyst=users["security_admin"].id,
            status=status, detected_at=created, created_by=users["analyst"].id,
            sla_due_at=created + timedelta(hours=4 if severity == "critical" else 24),
            created_at=created,
            response_checklist=[
                {"item": "Confirm the alert and scope", "done": True},
                {"item": "Preserve evidence", "done": True},
                {"item": "Contain affected systems", "done": status in ("contained", "eradicating", "recovering", "closed")},
                {"item": "Eradicate the root cause", "done": status in ("recovering", "closed")},
                {"item": "Restore and verify service", "done": status == "closed"},
                {"item": "Complete post-incident review", "done": status == "closed"},
            ],
        )
        if status in ("contained", "eradicating", "recovering", "closed"):
            incident.contained_at = created + timedelta(hours=6)
        if status in ("recovering", "closed"):
            incident.resolved_at = created + timedelta(hours=18)
        if status == "closed":
            incident.closed_at = created + timedelta(hours=30)
            incident.resolution = "Root cause removed, credentials rotated and monitoring added."
            incident.root_cause = "Weak configuration allowed unintended access."
            incident.post_incident_report = "Post-incident review completed. Two follow-up actions tracked."
        db.session.add(incident)
        db.session.flush()
        for offset, event_type, description in [
            (0, "created", "Incident registered"),
            (1, "status_changed", "Alert triaged by the on-call analyst"),
            (2, "assigned", "Assigned to the security operations lead"),
            (4, "status_changed", f"Status moved to {status}"),
        ]:
            db.session.add(IncidentTimeline(
                incident_id=incident.id, event_type=event_type, description=description,
                actor_id=users["analyst"].id, created_at=created + timedelta(hours=offset),
            ))
        db.session.add(IncidentComment(
            incident_id=incident.id, author_id=users["security_admin"].id,
            body="Investigation notes captured. Evidence stored with the incident record.",
            internal=True, created_at=created + timedelta(hours=2),
        ))
    db.session.commit()


def _seed_compliance(users):
    frameworks = [
        ("iso27001", "ISO/IEC 27001", "2022", "Information security management system controls."),
        ("soc2", "SOC 2 Trust Services Criteria", "2023", "Security, availability and confidentiality criteria."),
        ("asvs", "OWASP ASVS", "4.0.3", "Application security verification standard."),
        ("gdpr", "GDPR security controls", "2016/679", "Technical and organisational security measures."),
    ]
    control_sets = {
        "iso27001": [
            ("A.5.7", "Threat intelligence", "Security"),
            ("A.5.15", "Access control", "Access"),
            ("A.5.17", "Authentication information", "Access"),
            ("A.8.2", "Privileged access rights", "Access"),
            ("A.8.8", "Technical vulnerability management", "Operations"),
            ("A.8.9", "Configuration management", "Operations"),
            ("A.8.12", "Data leakage prevention", "Data"),
            ("A.8.16", "Monitoring activities", "Operations"),
            ("A.8.25", "Secure development life cycle", "Engineering"),
            ("A.8.28", "Secure coding", "Engineering"),
            ("A.5.24", "Incident management planning", "Operations"),
            ("A.5.29", "Security during disruption", "Resilience"),
        ],
        "soc2": [
            ("CC6.1", "Logical access security", "Access"),
            ("CC6.6", "Security against external threats", "Security"),
            ("CC6.7", "Data transmission restrictions", "Data"),
            ("CC7.1", "Vulnerability detection", "Operations"),
            ("CC7.2", "Security monitoring", "Operations"),
            ("CC7.3", "Security incident evaluation", "Operations"),
            ("CC8.1", "Change management", "Engineering"),
            ("A1.2", "Availability monitoring", "Resilience"),
        ],
        "asvs": [
            ("V1", "Architecture, design and threat modelling", "Engineering"),
            ("V2", "Authentication", "Access"),
            ("V3", "Session management", "Access"),
            ("V4", "Access control", "Access"),
            ("V5", "Validation, sanitisation and encoding", "Engineering"),
            ("V7", "Error handling and logging", "Operations"),
            ("V9", "Communication security", "Data"),
            ("V14", "Configuration", "Operations"),
        ],
        "gdpr": [
            ("Art.5", "Principles of processing", "Data"),
            ("Art.25", "Data protection by design", "Engineering"),
            ("Art.30", "Records of processing activities", "Governance"),
            ("Art.32", "Security of processing", "Security"),
            ("Art.33", "Breach notification", "Operations"),
        ],
    }
    statuses = ["implemented", "implemented", "partially_implemented", "implemented", "needs_review",
                "implemented", "not_started", "partially_implemented", "implemented", "implemented",
                "implemented", "not_applicable"]
    index = 0
    for key, name, version, description in frameworks:
        framework = ComplianceFramework(key=key, name=name, version=version, description=description)
        db.session.add(framework)
        db.session.flush()
        for ref, title, category in control_sets[key]:
            status = statuses[index % len(statuses)]
            control = ComplianceControl(
                framework_id=framework.id, control_ref=ref, title=title, category=category,
                description=f"{title}. Evidence is reviewed by the control owner.",
                owner_id=list(users.values())[index % len(users)].id,
                implementation_status=status,
                implementation_notes="Control operation described in the ISMS documentation." if status != "not_started" else "",
                last_reviewed_at=_days_ago(10 + index),
            )
            db.session.add(control)
            db.session.flush()
            db.session.add(ComplianceAssessment(
                control_id=control.id, status=status, notes="Periodic control review.",
                assessed_by=users["auditor"].id, assessed_at=_days_ago(10 + index),
            ))
            if status in ("implemented", "partially_implemented"):
                db.session.add(ComplianceEvidence(
                    control_id=control.id, title=f"{ref} control evidence",
                    description="Screenshot and policy extract for the quarterly review.",
                    original_name=f"{ref.lower()}-evidence.txt",
                    file_path="", content_type="text/plain", size_bytes=0,
                    sha256="", review_status="approved" if status == "implemented" else "pending",
                    reviewed_by=users["auditor"].id if status == "implemented" else None,
                    reviewed_at=_days_ago(5) if status == "implemented" else None,
                    uploaded_by=users["security_admin"].id,
                ))
            index += 1
    db.session.commit()


def _seed_notifications(users):
    items = [
        (users["analyst"], "critical_vulnerability", "Critical vulnerability detected",
         "Public access block is disabled on the evidence bucket.", "critical", "/vulnerabilities", False),
        (users["analyst"], "new_incident", "New incident registered",
         "Customer reported cross-account data access.", "critical", "/incidents", False),
        (users["security_admin"], "assessment_completed", "Assessment completed",
         "Atlas production baseline completed with 2 failed checks.", "medium", "/assessments", True),
        (users["developer"], "remediation_overdue", "Remediation task is overdue",
         "TASK-2026-3002 passed its due date.", "high", "/remediation", False),
        (users["admin"], "system", "Welcome to SecureOps",
         "Your security operations workspace is ready.", "informational", "/dashboard", True),
    ]
    for user, notif_type, title, message, severity, link, is_read in items:
        db.session.add(Notification(
            user_id=user.id, type=notif_type, title=title, message=message,
            severity=severity, link=link, is_read=is_read,
            read_at=_days_ago(1) if is_read else None,
            created_at=_days_ago(random.randint(0, 5)),
        ))
    db.session.commit()


def _seed_policies(users):
    policies = [
        ("session.access_token_minutes", 15, "Access token lifetime in minutes.", "authentication"),
        ("password.min_length", 12, "Minimum password length.", "authentication"),
        ("assessment.rate_limit_per_minute", 60, "Maximum requests per minute per assessment target.", "assessments"),
        ("notification.overdue_escalation_hours", 24, "Hours after a missed due date before escalation.", "notifications"),
        ("retention.audit_years", 7, "Audit log retention period.", "audit"),
        ("upload.max_megabytes", 10, "Maximum evidence upload size.", "files"),
    ]
    for key, value, description, category in policies:
        db.session.add(SecurityPolicy(key=key, value=value, description=description,
                                      category=category, updated_by=users["admin"].id))
    db.session.commit()


def _seed_integrations():
    integrations = [
        ("OWASP ZAP", "scanner", "http://zap:8080", {"mode": "baseline"}),
        ("Semgrep", "scanner", "", {"config": "auto"}),
        ("Trivy", "scanner", "", {"scanners": "vuln,misconfig,secret"}),
        ("Gitleaks", "scanner", "", {"redact": True}),
        ("Checkov", "scanner", "", {"framework": "all"}),
        ("Slack notifications", "notification", "", {"channel": "#security-alerts"}),
    ]
    for name, kind, base_url, config in integrations:
        db.session.add(Integration(name=name, kind=kind, base_url=base_url, config=config,
                                   status="not_configured", is_enabled=False))
    db.session.commit()


def _seed_audit_history(users, assets):
    events = [
        ("user.created", "user", users["developer"].id, users["admin"]),
        ("asset.created", "asset", assets["Atlas CRM"].id, users["security_admin"]),
        ("vulnerability.created", "vulnerability", None, users["analyst"]),
        ("incident.status_changed", "incident", None, users["security_admin"]),
        ("assessment.job.completed", "assessment_job", None, users["analyst"]),
        ("report.generated", "report", None, users["management"]),
        ("auth.login", "user", users["admin"].id, users["admin"]),
    ]
    for index, (action, resource_type, resource_id, actor) in enumerate(events):
        entry = write_audit(action, resource_type, resource_id or "seed-resource", actor=actor,
                            new_state={"source": "seed"}, commit=False)
        if entry:
            # Keep the audit trail inside the seeded window, oldest event first so
            # the hash chain stays valid.
            entry.timestamp = _days_ago(5 - index)
            entry.entry_hash = entry.compute_hash()
            db.session.add(entry)
    db.session.commit()


def _seed_evidence_files():
    """Create small placeholder evidence text files so downloads work in development."""
    upload_root = Path(current_app.config["UPLOAD_DIR"])
    folder = upload_root / "compliance-evidence"
    folder.mkdir(parents=True, exist_ok=True)
    from app.common.utilities.security import sha256_bytes
    for evidence in ComplianceEvidence.query.filter(ComplianceEvidence.file_path == "").all():
        content = f"Development placeholder for {evidence.title}. Replace with real evidence.".encode()
        path = folder / f"{evidence.id}.txt"
        path.write_bytes(content)
        evidence.file_path = str(Path("uploads") / "compliance-evidence" / path.name)
        evidence.size_bytes = len(content)
        evidence.sha256 = sha256_bytes(content)
    db.session.commit()
