"""Scanner adapter contract.

Adapters return CheckResult objects. They must never exploit a vulnerability.
Real adapters execute the scanner; when a scanner is not installed the
adapter reports status="unavailable" and the engine records a skipped check.
"""
from dataclasses import dataclass, field


@dataclass
class CheckResult:
    check_key: str
    check_name: str
    category: str
    status: str  # passed | failed | error | skipped
    title: str = ""
    description: str = ""
    severity: str | None = None
    evidence: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)
    duration_ms: int = 0


class ScannerAdapter:
    key = "base"
    name = "Base adapter"
    category = "configuration"
    requires_tool = True
    safe = True

    def available(self) -> tuple[bool, str]:
        return True, "ready"

    def run(self, target: dict) -> list[CheckResult]:
        raise NotImplementedError

    def skipped(self, reason: str) -> CheckResult:
        return CheckResult(
            check_key=f"{self.key}.unavailable",
            check_name=f"{self.name} unavailable",
            category=self.category,
            status="skipped",
            title=f"{self.name} did not run",
            description=reason,
            raw={"available": False},
        )
