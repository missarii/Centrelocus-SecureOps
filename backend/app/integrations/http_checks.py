"""Real, non-destructive HTTP/TLS checks against authorized assets."""
import http.client
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from flask import current_app

from app.integrations.base import CheckResult, ScannerAdapter

USER_AGENT = "Centrelocus-SecureOps-Assessment/1.0 (authorized safe scan)"


def _fetch(url: str, method="GET", timeout=None):
    timeout = timeout or current_app.config["ASSESSMENT_HTTP_TIMEOUT"]
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    context = ssl.create_default_context()
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
            body = b"" if method == "HEAD" else resp.read(65536)
            return {
                "ok": True,
                "status": resp.status,
                "headers": {k.lower(): v for k, v in resp.headers.items()},
                "body_preview": body[:2048].decode("utf-8", "replace"),
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "final_url": resp.geturl(),
            }
    except urllib.error.HTTPError as err:
        return {
            "ok": True,
            "status": err.code,
            "headers": {k.lower(): v for k, v in err.headers.items()} if err.headers else {},
            "body_preview": "",
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
            "final_url": url,
        }
    except Exception as err:
        return {"ok": False, "error": f"{err.__class__.__name__}: {err}", "elapsed_ms": int((time.perf_counter() - started) * 1000)}


class SecurityHeadersScanner(ScannerAdapter):
    key = "http_security_headers"
    name = "HTTP security headers"
    category = "web_security"
    requires_tool = False

    REQUIRED = {
        "strict-transport-security": ("medium", "HSTS header is missing", "Add Strict-Transport-Security with a max-age of at least one year."),
        "content-security-policy": ("medium", "Content-Security-Policy header is missing", "Define a restrictive CSP for the application."),
        "x-content-type-options": ("low", "X-Content-Type-Options header is missing", "Send X-Content-Type-Options: nosniff."),
        "x-frame-options": ("low", "Clickjacking protection header is missing", "Send X-Frame-Options: DENY or use CSP frame-ancestors."),
        "referrer-policy": ("low", "Referrer-Policy header is missing", "Send Referrer-Policy: no-referrer or strict-origin-when-cross-origin."),
    }

    def run(self, target: dict) -> list[CheckResult]:
        url = (target.get("base_url") or "").strip()
        results = []
        if not url.lower().startswith(("http://", "https://")):
            return [CheckResult(
                check_key="http.headers.no_url", check_name="Security headers check",
                category=self.category, status="skipped",
                title="Asset has no usable base URL", description="Set a base URL before running HTTP checks.",
            )]
        started = time.perf_counter()
        response = _fetch(url)
        duration = int((time.perf_counter() - started) * 1000)
        if not response["ok"]:
            return [CheckResult(
                check_key="http.headers.unreachable", check_name="Security headers check",
                category=self.category, status="error", title="Target could not be reached",
                description=response.get("error", "Connection failed"), evidence={"url": url},
                duration_ms=duration,
            )]
        headers = response["headers"]
        evidence = {"url": url, "status": response["status"], "headers": headers}
        if url.startswith("http://"):
            results.append(CheckResult(
                check_key="http.https.enforced", check_name="HTTPS enforcement", category=self.category,
                status="failed", severity="high", title="Asset is served over plain HTTP",
                description="HTTPS is not enforced for this asset.",
                evidence=evidence, duration_ms=duration,
            ))
        else:
            results.append(CheckResult(
                check_key="http.https.enforced", check_name="HTTPS enforcement", category=self.category,
                status="passed", title="HTTPS is used", evidence=evidence, duration_ms=duration,
            ))
        for header, (severity, title, recommendation) in self.REQUIRED.items():
            present = header in headers
            results.append(CheckResult(
                check_key=f"http.header.{header}", check_name=f"Header: {header}",
                category=self.category, status="passed" if present else "failed",
                severity=None if present else severity,
                title=f"{header} present" if present else title,
                description=recommendation if not present else "",
                evidence={"header": header, "value": headers.get(header)},
            ))
        server = headers.get("server", "")
        results.append(CheckResult(
            check_key="http.server_disclosure", check_name="Server version disclosure",
            category=self.category, status="failed" if any(ch.isdigit() for ch in server) else "passed",
            severity="low" if any(ch.isdigit() for ch in server) else None,
            title="Server header discloses a version" if any(ch.isdigit() for ch in server) else "Server header is not revealing",
            description="Remove detailed version information from the Server header." if any(ch.isdigit() for ch in server) else "",
            evidence={"server": server},
        ))
        return results


class TlsScanner(ScannerAdapter):
    key = "tls_certificate"
    name = "TLS certificate and protocol"
    category = "ssl_tls"
    requires_tool = False

    def run(self, target: dict) -> list[CheckResult]:
        url = (target.get("base_url") or "").strip()
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname:
            return [CheckResult(
                check_key="tls.not_https", check_name="TLS configuration", category=self.category,
                status="skipped", title="No HTTPS endpoint to inspect",
                description="This asset is not served over HTTPS, so certificate checks were skipped.",
            )]
        host = parsed.hostname
        port = parsed.port or 443
        results = []
        started = time.perf_counter()
        try:
            context = ssl.create_default_context()
            with socket.create_connection((host, port), timeout=current_app.config["ASSESSMENT_HTTP_TIMEOUT"]) as sock:
                with context.wrap_socket(sock, server_hostname=host) as tls:
                    cert = tls.getpeercert()
                    protocol = tls.version()
            duration = int((time.perf_counter() - started) * 1000)
            expires = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
            days_left = (expires - datetime.now(timezone.utc)).days
            results.append(CheckResult(
                check_key="tls.valid", check_name="TLS certificate validity", category=self.category,
                status="passed", title="Certificate is valid",
                evidence={"subject": cert.get("subject"), "issuer": cert.get("issuer"), "expires": expires.isoformat(), "days_left": days_left},
                duration_ms=duration,
            ))
            if days_left < 14:
                results.append(CheckResult(
                    check_key="tls.expiry", check_name="Certificate expiry", category=self.category,
                    status="failed", severity="high" if days_left < 7 else "medium",
                    title=f"Certificate expires in {days_left} days",
                    description="Renew the TLS certificate before it expires.",
                    evidence={"days_left": days_left},
                ))
            results.append(CheckResult(
                check_key="tls.protocol", check_name="TLS protocol version", category=self.category,
                status="failed" if protocol in ("TLSv1", "TLSv1.1") else "passed",
                severity="high" if protocol in ("TLSv1", "TLSv1.1") else None,
                title=f"Negotiated {protocol}",
                description="Disable TLS 1.0 and TLS 1.1." if protocol in ("TLSv1", "TLSv1.1") else "",
                evidence={"protocol": protocol},
            ))
        except ssl.SSLCertVerificationError as err:
            results.append(CheckResult(
                check_key="tls.valid", check_name="TLS certificate validity", category=self.category,
                status="failed", severity="high", title="TLS certificate verification failed",
                description=str(err), duration_ms=int((time.perf_counter() - started) * 1000),
            ))
        except Exception as err:
            results.append(CheckResult(
                check_key="tls.connection", check_name="TLS connection", category=self.category,
                status="error", title="TLS connection failed", description=f"{err.__class__.__name__}: {err}",
                duration_ms=int((time.perf_counter() - started) * 1000),
            ))
        return results


class ApiAuthScanner(ScannerAdapter):
    """Checks that an API path rejects unauthenticated requests."""
    key = "api_auth_probe"
    name = "API authentication probe"
    category = "api_security"
    requires_tool = False

    def run(self, target: dict) -> list[CheckResult]:
        base = (target.get("base_url") or "").rstrip("/")
        path = (target.get("metadata") or {}).get("api_probe_path", "/api/v1/auth/me")
        if not base:
            return [self.skipped("Asset has no base URL.")]
        url = base + path
        response = _fetch(url)
        if not response["ok"]:
            return [CheckResult(
                check_key="api.auth.unreachable", check_name="Unauthenticated API access check",
                category=self.category, status="error", title="API probe failed",
                description=response.get("error", ""),
            )]
        status = response["status"]
        if status in (401, 403):
            return [CheckResult(
                check_key="api.auth.enforced", check_name="Unauthenticated API access check",
                category=self.category, status="passed",
                title="API rejects unauthenticated requests",
                evidence={"url": url, "status": status},
            )]
        if 200 <= status < 300:
            return [CheckResult(
                check_key="api.auth.enforced", check_name="Unauthenticated API access check",
                category=self.category, status="failed", severity="high",
                title="API returned data without authentication",
                description=f"The probe endpoint answered HTTP {status} with no credentials.",
                evidence={"url": url, "status": status, "body_preview": response.get("body_preview", "")[:500]},
            )]
        return [CheckResult(
            check_key="api.auth.enforced", check_name="Unauthenticated API access check",
            category=self.category, status="passed",
            title="API did not expose data",
            evidence={"url": url, "status": status},
        )]


class ExposedConfigScanner(ScannerAdapter):
    """Checks well-known sensitive paths with plain GET requests (no exploitation)."""
    key = "exposed_configuration"
    name = "Exposed configuration files"
    category = "configuration"
    requires_tool = False

    PATHS = ["/.env", "/.git/HEAD", "/config.json", "/.well-known/security.txt"]

    def run(self, target: dict) -> list[CheckResult]:
        base = (target.get("base_url") or "").rstrip("/")
        if not base:
            return [self.skipped("Asset has no base URL.")]
        results = []
        for path in self.PATHS:
            if path.endswith("security.txt"):
                continue
            url = base + path
            response = _fetch(url)
            if not response["ok"]:
                results.append(CheckResult(
                    check_key=f"config{path}", check_name=f"Exposed {path}", category=self.category,
                    status="error", title=f"Could not probe {path}", description=response.get("error", ""),
                ))
                continue
            exposed = response["status"] == 200 and len(response.get("body_preview", "")) > 0
            if path == "/.env":
                exposed = exposed and "=" in response.get("body_preview", "")
            results.append(CheckResult(
                check_key=f"config{path}", check_name=f"Exposed {path}", category=self.category,
                status="failed" if exposed else "passed", severity="critical" if exposed else None,
                title=f"{path} is publicly accessible" if exposed else f"{path} is not accessible",
                description="Block access to this file at the edge and rotate any exposed secrets."
                if exposed else "",
                evidence={"url": url, "status": response["status"]},
            ))
        return results
