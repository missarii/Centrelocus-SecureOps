"""Adapter registry: category -> adapters. Add new tools here."""
from app.integrations.base import ScannerAdapter
from app.integrations.external_scanners import (
    CheckovScanner, GitleaksScanner, SemgrepScanner, TrivyScanner, ZapScanner,
)
from app.integrations.http_checks import (
    ApiAuthScanner, ExposedConfigScanner, SecurityHeadersScanner, TlsScanner,
)

ADAPTERS: list[ScannerAdapter] = [
    SecurityHeadersScanner(),
    TlsScanner(),
    ApiAuthScanner(),
    ExposedConfigScanner(),
    ZapScanner(),
    SemgrepScanner(),
    TrivyScanner(),
    GitleaksScanner(),
    CheckovScanner(),
]


def adapters_for(categories: list[str]) -> list[ScannerAdapter]:
    wanted = set(categories or [])
    return [a for a in ADAPTERS if a.category in wanted]


def adapter_catalog() -> list[dict]:
    items = []
    for adapter in ADAPTERS:
        available, message = adapter.available()
        items.append({
            "key": adapter.key,
            "name": adapter.name,
            "category": adapter.category,
            "requires_tool": adapter.requires_tool,
            "available": available,
            "message": message,
        })
    return items
