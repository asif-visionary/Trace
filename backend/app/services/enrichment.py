"""Layer 3 optional public indicator threat-intelligence enrichment with caching."""

from __future__ import annotations

import ipaddress
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.repositories import investigation_repo
from app.schemas.investigation import ThreatIntelItem, ThreatIntelResponse

_RFC5737_NETS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
_CACHE_TTL_HOURS = 24


def _cache_path() -> Path:
    path = settings.DERIVED_STORAGE_DIR / "ti_cache.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _load_cache() -> dict[str, dict[str, Any]]:
    path = _cache_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_cache(cache: dict[str, dict[str, Any]]) -> None:
    _cache_path().write_text(json.dumps(cache, indent=2), encoding="utf-8")


def _is_public_routable_ip(ip_str: str) -> tuple[bool, str]:
    try:
        addr = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False, "Invalid IP syntax."

    if addr.version == 4:
        for net in _RFC5737_NETS:
            if addr in net:
                return False, f"RFC 5737 synthetic documentation IP ({net}); external lookup skipped."

    if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast or addr.is_reserved or addr.is_unspecified:
        return False, "Non-public/reserved IP range; external lookup skipped."

    return True, ""


def enrich_case_ips(case_id: str, entities: list[Any]) -> ThreatIntelResponse:
    """
    Optionally enrich extracted public IP indicators using cached IPinfo Lite / AbuseIPDB lookups.
    Never queries private, loopback, or RFC 5737 synthetic test IPs externally.
    """
    providers: list[str] = []
    if settings.IPINFO_TOKEN:
        providers.append("IPinfo Lite")
    if settings.ABUSEIPDB_API_KEY:
        providers.append("AbuseIPDB")

    ip_entities = [e for e in entities if getattr(e, "entity_type", "") == "ip"]
    cache = _load_cache()
    now = datetime.now(timezone.utc)
    items: list[ThreatIntelItem] = []
    public_queried = 0
    reserved_skipped = 0
    cache_dirty = False

    with httpx.Client(timeout=6.0, trust_env=False) as client:
        for ent in ip_entities:
            ip_val = str(ent.canonical_value)
            is_public, skip_reason = _is_public_routable_ip(ip_val)
            if not is_public:
                reserved_skipped += 1
                items.append(
                    ThreatIntelItem(
                        indicator=ip_val,
                        status="reserved_offline",
                        is_public_routable=False,
                        cached=False,
                        sources=["Local RFC Classification"],
                        notes=skip_reason,
                    )
                )
                continue

            if not providers:
                items.append(
                    ThreatIntelItem(
                        indicator=ip_val,
                        status="unconfigured",
                        is_public_routable=True,
                        cached=False,
                        notes="No external threat-intel keys (IPINFO_TOKEN / ABUSEIPDB_API_KEY) configured in .env.",
                    )
                )
                continue

            cached_entry = cache.get(ip_val)
            if cached_entry and isinstance(cached_entry.get("fetched_at_utc"), str):
                try:
                    fetched_dt = datetime.fromisoformat(cached_entry["fetched_at_utc"])
                    if now - fetched_dt < timedelta(hours=_CACHE_TTL_HOURS):
                        items.append(ThreatIntelItem(**{**cached_entry, "cached": True}))
                        public_queried += 1
                        continue
                except Exception:
                    pass

            asn: str | None = None
            as_name: str | None = None
            country: str | None = None
            abuse_score: int | None = None
            total_reports: int | None = None
            sources_used: list[str] = []
            notes_parts: list[str] = []

            if settings.IPINFO_TOKEN:
                try:
                    r = client.get(
                        f"https://api.ipinfo.io/lite/{ip_val}",
                        headers={"Authorization": f"Bearer {settings.IPINFO_TOKEN}"},
                    )
                    if r.status_code == 200:
                        data = r.json()
                        asn = data.get("asn")
                        as_name = data.get("as_name") or data.get("as_domain")
                        country = data.get("country") or data.get("country_code")
                        sources_used.append("IPinfo Lite")
                    else:
                        notes_parts.append(f"IPinfo status {r.status_code}")
                except Exception as exc:
                    notes_parts.append(f"IPinfo lookup unavailable: {type(exc).__name__}")

            if settings.ABUSEIPDB_API_KEY:
                try:
                    r2 = client.get(
                        "https://api.abuseipdb.com/api/v2/check",
                        params={"ipAddress": ip_val, "maxAgeInDays": 90},
                        headers={"Key": settings.ABUSEIPDB_API_KEY, "Accept": "application/json"},
                    )
                    if r2.status_code == 200:
                        d2 = r2.json().get("data") or {}
                        abuse_score = d2.get("abuseConfidenceScore")
                        total_reports = d2.get("totalReports")
                        country = country or d2.get("countryCode")
                        sources_used.append("AbuseIPDB v2")
                    else:
                        notes_parts.append(f"AbuseIPDB status {r2.status_code}")
                except Exception as exc:
                    notes_parts.append(f"AbuseIPDB lookup unavailable: {type(exc).__name__}")

            fetched_iso = now.isoformat()
            item = ThreatIntelItem(
                indicator=ip_val,
                status="enriched" if sources_used else "error",
                is_public_routable=True,
                cached=False,
                fetched_at_utc=fetched_iso,
                sources=sources_used,
                asn=asn,
                as_name=as_name,
                country=country,
                abuse_confidence_score=abuse_score,
                total_reports=total_reports,
                notes="; ".join(notes_parts) if notes_parts else "Public reputation check completed.",
            )
            items.append(item)
            public_queried += 1
            if sources_used:
                cache[ip_val] = item.model_dump(mode="json")
                cache_dirty = True

    if cache_dirty:
        _save_cache(cache)

    investigation_repo.record_audit_event(
        "THREAT_INTEL_ENRICHMENT",
        case_id=case_id,
        details={
            "total_ips": len(items),
            "public_queried": public_queried,
            "reserved_skipped": reserved_skipped,
            "providers": providers,
        },
    )

    return ThreatIntelResponse(
        case_id=case_id,
        providers_configured=providers,
        total_indicators=len(items),
        public_queried=public_queried,
        reserved_skipped=reserved_skipped,
        items=items,
    )
