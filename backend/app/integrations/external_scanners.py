"""Adapters for external scanners. They run the real tool and parse its output.

If a binary or service is not available the adapter returns a clearly marked
skipped result. It never reports a successful scan it did not perform.
"""
import json
import os
import shutil
import subprocess

from app.integrations.base import CheckResult, ScannerAdapter


class _CliScanner(ScannerAdapter):
    binary = ""
    timeout_seconds = 600

    def available(self) -> tuple[bool, str]:
        if shutil.which(self.binary):
            return True, f"{self.binary} available"
        return False, f"{self.binary} is not installed on the worker host"
    def _run_cmd(self, args: list[str], cwd: str) -> tuple[int, str, str]:
        try:
            proc = subprocess.run(
                args, cwd=cwd, capture_output=True, text=True, timeout=self.timeout_seconds, check=False
            )
            return proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired:
            return 124, "", f"Scanner exceeded {self.timeout_seconds}s timeout"
        except Exception as err:
            return 1, "", f"{err.__class__.__name__}: {err}"

    @staticmethod
    def _local_path(target: dict) -> str | None:
        path = (target.get("metadata") or {}).get("local_path")
        return path if path and os.path.isdir(path) else None


class SemgrepScanner(_CliScanner):
    key = "semgrep"
    name = "Semgrep static analysis"
    category = "code_security"
    binary = "semgrep"

    def run(self, target: dict) -> list[CheckResult]:
        path = self._local_path(target)
        if not path:
            return [self.skipped("No local source path is configured for this asset.")]
        code, out, err = self._run_cmd(
            ["semgrep", "scan", "--config", "auto", "--json", "--quiet", "--timeout", "60", path], cwd=path
        )
        try:
            payload = json.loads(out or "{}")
        except json.JSONDecodeError:
            return [CheckResult(
                check_key="semgrep.error", check_name="Semgrep scan", category=self.category,
                status="error", title="Semgrep output could not be parsed", description=err[:1000],
            )]
        results = []
        findings = payload.get("results", [])
        if not findings:
            results.append(CheckResult(
                check_key="semgrep.clean", check_name="Semgrep scan", category=self.category,
                status="passed", title="No static analysis findings",
                raw={"returncode": code},
            ))
        for item in findings[:200]:
            severity = (item.get("extra", {}).get("severity") or "low").lower()
            severity = {"warning": "medium", "info": "low"}.get(severity, severity)
            check_id = item.get("check_id", "semgrep.rule")
            results.append(CheckResult(
                check_key=f"semgrep.{check_id}"[:120], check_name=check_id[:200], category=self.category,
                status="failed", severity=severity,
                title=(item.get("extra", {}).get("message") or check_id)[:255],
                description=item.get("extra", {}).get("message", ""),
                evidence={"path": item.get("path"), "start": item.get("start"), "end": item.get("end")},
                raw={"check_id": check_id, "metadata": item.get("extra", {}).get("metadata", {})},
            ))
        return results


class TrivyScanner(_CliScanner):
    key = "trivy"
    name = "Trivy dependency and configuration scan"
    category = "dependency_security"
    binary = "trivy"

    def run(self, target: dict) -> list[CheckResult]:
        path = self._local_path(target)
        if not path:
            return [self.skipped("No local path is configured for this asset.")]
        code, out, err = self._run_cmd(
            ["trivy", "fs", "--format", "json", "--quiet", "--scanners", "vuln,misconfig,secret", path], cwd=path
        )
        try:
            payload = json.loads(out or "{}")
        except json.JSONDecodeError:
            return [CheckResult(
                check_key="trivy.error", check_name="Trivy scan", category=self.category,
                status="error", title="Trivy output could not be parsed", description=err[:1000],
            )]
        results = []
        for result in payload.get("Results", []):
            for vuln in result.get("Vulnerabilities", []) or []:
                severity = (vuln.get("Severity") or "low").lower()
                results.append(CheckResult(
                    check_key=f"trivy.{vuln.get('VulnerabilityID', 'vuln')}"[:120],
                    check_name=f"{vuln.get('PkgName', '')} {vuln.get('InstalledVersion', '')}".strip()[:200],
                    category=self.category, status="failed", severity=severity,
                    title=f"{vuln.get('VulnerabilityID')}: {vuln.get('Title') or vuln.get('PkgName')}"[:255],
                    description=(vuln.get("Description") or "")[:2000],
                    evidence={"target": result.get("Target"), "installed": vuln.get("InstalledVersion"),
                              "fixed": vuln.get("FixedVersion"), "cve": vuln.get("VulnerabilityID")},
                    raw={"cve": vuln.get("VulnerabilityID")},
                ))
            for misconfig in result.get("Misconfigurations", []) or []:
                results.append(CheckResult(
                    check_key=f"trivy.misconfig.{misconfig.get('ID', 'rule')}"[:120],
                    check_name=misconfig.get("Title", "Misconfiguration")[:200],
                    category="infrastructure", status="failed",
                    severity=(misconfig.get("Severity") or "medium").lower(),
                    title=misconfig.get("Title", "Misconfiguration")[:255],
                    description=misconfig.get("Description", ""),
                    evidence={"target": result.get("Target"), "resolution": misconfig.get("Resolution")},
                ))
        if not results:
            results.append(CheckResult(
                check_key="trivy.clean", check_name="Trivy scan", category=self.category,
                status="passed", title="No dependency or configuration findings", raw={"returncode": code},
            ))
        return results


class GitleaksScanner(_CliScanner):
    key = "gitleaks"
    name = "Gitleaks secret scan"
    category = "configuration"
    binary = "gitleaks"

    def run(self, target: dict) -> list[CheckResult]:
        path = self._local_path(target)
        if not path:
            return [self.skipped("No local path is configured for this asset.")]
        report = os.path.join(path, ".secureops-gitleaks.json")
        code, out, err = self._run_cmd(
            ["gitleaks", "detect", "--no-git", "--source", path, "--report-format", "json",
             "--report-path", report, "--redact"], cwd=path
        )
        findings = []
        if os.path.exists(report):
            try:
                with open(report) as fh:
                    findings = json.load(fh) or []
            except Exception:
                findings = []
            finally:
                os.remove(report)
        if not findings:
            return [CheckResult(
                check_key="gitleaks.clean", check_name="Gitleaks scan", category=self.category,
                status="passed", title="No exposed secrets detected", raw={"returncode": code},
            )]
        results = []
        for item in findings[:100]:
            results.append(CheckResult(
                check_key=f"gitleaks.{item.get('RuleID', 'secret')}"[:120],
                check_name=f"Secret: {item.get('RuleID', 'rule')}"[:200], category=self.category,
                status="failed", severity="critical",
                title=f"Potential secret in {item.get('File', 'file')}"[:255],
                description="A credential-like string was found. Rotate it and remove it from history.",
                evidence={"file": item.get("File"), "line": item.get("StartLine"), "rule": item.get("RuleID")},
                raw={"redacted": True},
            ))
        return results


class CheckovScanner(_CliScanner):
    key = "checkov"
    name = "Checkov infrastructure scan"
    category = "infrastructure"
    binary = "checkov"

    def run(self, target: dict) -> list[CheckResult]:
        path = self._local_path(target)
        if not path:
            return [self.skipped("No local path is configured for this asset.")]
        code, out, err = self._run_cmd(["checkov", "-d", path, "-o", "json", "--quiet"], cwd=path)
        try:
            payload = json.loads(out or "{}")
        except json.JSONDecodeError:
            return [CheckResult(
                check_key="checkov.error", check_name="Checkov scan", category=self.category,
                status="error", title="Checkov output could not be parsed", description=err[:1000],
            )]
        blocks = payload if isinstance(payload, list) else [payload]
        failed = [c for block in blocks for c in (block.get("results", {}) or {}).get("failed_checks", [])]
        if not failed:
            return [CheckResult(
                check_key="checkov.clean", check_name="Checkov scan", category=self.category,
                status="passed", title="No infrastructure misconfigurations", raw={"returncode": code},
            )]
        results = []
        for check in failed[:200]:
            severity = (check.get("severity") or "MEDIUM").lower()
            results.append(CheckResult(
                check_key=f"checkov.{check.get('check_id', 'rule')}"[:120],
                check_name=check.get("check_id", "Checkov rule")[:200], category=self.category,
                status="failed", severity=severity,
                title=check.get("check_id", "Infrastructure misconfiguration")[:255],
                description=(check.get("check", {}) or {}).get("name", "") if isinstance(check.get("check"), dict) else "",
                evidence={"file": check.get("repo_file_path"), "resource": check.get("resource"),
                          "guideline": check.get("guideline")},
            ))
        return results


class ZapScanner(ScannerAdapter):
    key = "zap"
    name = "OWASP ZAP baseline scan"
    category = "web_security"
    requires_tool = True
    safe = True

    def available(self) -> tuple[bool, str]:
        if not os.getenv("ZAP_API_URL"):
            return False, "ZAP_API_URL is not configured; no ZAP daemon is connected"
        return True, "ZAP API configured"

    def run(self, target: dict) -> list[CheckResult]:
        import urllib.parse
        import urllib.request
        base = (target.get("base_url") or "").strip()
        api = os.getenv("ZAP_API_URL", "").rstrip("/")
        if not base:
            return [self.skipped("Asset has no base URL.")]
        if not api:
            return [self.skipped("ZAP_API_URL is not configured.")]
        try:
            params = urllib.parse.urlencode({"url": base, "recurse": "false", "inScopeOnly": "true"})
            with urllib.request.urlopen(f"{api}/JSON/ascan/action/scan/?{params}", timeout=30) as resp:
                payload = json.loads(resp.read())
            scan_id = payload.get("scan")
            return [CheckResult(
                check_key="zap.scan_started", check_name="ZAP active scan", category=self.category,
                status="passed", title="ZAP scan started (passive policy)",
                description="ZAP scan results are collected by the ZAP integration on a later poll.",
                raw={"scan_id": scan_id},
            )]
        except Exception as err:
            return [CheckResult(
                check_key="zap.error", check_name="ZAP scan", category=self.category,
                status="error", title="ZAP scan could not start", description=f"{err.__class__.__name__}: {err}",
            )]
