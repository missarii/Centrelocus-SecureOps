"""Import every model so SQLAlchemy metadata and Alembic see all tables."""
from app.modules.users.models import Permission, Role, User, role_permissions, user_roles  # noqa: F401
from app.modules.authentication.models import PasswordResetToken, RefreshToken  # noqa: F401
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.assets.models import Asset, AssetRelationship  # noqa: F401
from app.modules.assessments.models import (  # noqa: F401
    Assessment, AssessmentJob, AssessmentProfile, AssessmentResult,
)
from app.modules.vulnerabilities.models import Vulnerability, VulnerabilityEvidence  # noqa: F401
from app.modules.incidents.models import (  # noqa: F401
    Incident, IncidentAttachment, IncidentComment, IncidentTimeline,
)
from app.modules.remediation.models import RemediationComment, RemediationTask  # noqa: F401
from app.modules.notifications.models import Notification, NotificationPreference  # noqa: F401
from app.modules.compliance.models import (  # noqa: F401
    ComplianceAssessment, ComplianceControl, ComplianceEvidence, ComplianceFramework,
)
from app.modules.settings.models import Integration, Report, SecurityPolicy  # noqa: F401
