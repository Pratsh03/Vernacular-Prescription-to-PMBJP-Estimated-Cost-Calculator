"""Find nearby Jan Aushadhi Kendras and affordable generic pharmacies via OpenStreetMap."""

from __future__ import annotations

import json
import logging
import math
import re
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

USER_AGENT = "JanAushadhiCostEstimator/1.2 (educational-tool)"
JAN_AUSHADHI_RE = re.compile(
    r"(?:jan\s*aushadhi|janaushadhi|pmbjp|bppi|pradhan\s*mantri|generic\s*med)",
    re.IGNORECASE,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _fetch_json(url: str, data: bytes | None = None, timeout: int = 12) -> dict | list:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"

    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace").strip()
        if not raw:
            raise ValueError("Empty response from map server")
        return json.loads(raw)


def geocode_india(query: str) -> dict | None:
    """Resolve an Indian city, area, or PIN code to {lat, lon, display_name}."""
    q = (query or "").strip()
    if not q:
        return None
    params = urllib.parse.urlencode(
        {
            "q": q,
            "format": "json",
            "countrycodes": "in",
            "limit": 1,
        }
    )
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    try:
        rows = _fetch_json(url, timeout=8)
    except Exception:
        return None
    if not isinstance(rows, list) or not rows:
        return None
    top = rows[0]
    try:
        return {
            "lat": float(top["lat"]),
            "lon": float(top["lon"]),
            "display_name": str(top.get("display_name") or q),
        }
    except (KeyError, TypeError, ValueError):
        return None


def find_nearby_stores(lat: float, lon: float, radius_m: int = 8000, limit: int = 25) -> dict:
    """Query Overpass API for Jan Aushadhi Kendras and nearby pharmacies."""
    radius_m = max(1000, min(int(radius_m), 25000))
    overpass_query = (
        f"[out:json][timeout:10];"
        f"("
        f'node["amenity"="pharmacy"](around:{radius_m},{lat},{lon});'
        f'way["amenity"="pharmacy"](around:{radius_m},{lat},{lon});'
        f'node["shop"="chemist"](around:{radius_m},{lat},{lon});'
        f'node["name"~"jan aushadhi|janaushadhi|pmbjp|generic",i](around:{radius_m},{lat},{lon});'
        f");"
        f"out center {max(limit * 2, 40)};"
    )
    gmaps_search = (
        f"https://www.google.com/maps/search/Jan+Aushadhi+Kendra/@{lat:.6f},{lon:.6f},14z"
    )

    overpass_endpoints = (
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    )
    elements = None
    last_exc: Exception | None = None
    payload = urllib.parse.urlencode({"data": overpass_query}).encode("utf-8")
    for endpoint in overpass_endpoints:
        try:
            res = _fetch_json(endpoint, data=payload, timeout=12)
            if isinstance(res, dict):
                elements = res.get("elements", [])
                break
        except Exception as exc:
            last_exc = exc
            logger.warning("Overpass lookup failed for %s: %s", endpoint, exc)

    if elements is None:
        logger.warning("All Overpass endpoints failed: %s", last_exc)
        return {
            "lat": lat,
            "lon": lon,
            "stores": [],
            "fallback": True,
            "reason": "Live map directory is busy right now. Use the Google Maps link below.",
            "google_maps_url": gmaps_search,
        }

    stores: list[dict] = []
    seen: set[str] = set()
    for el in elements:
        tags = el.get("tags") or {}
        center = el.get("center") or {}
        s_lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        s_lon = el.get("lon") if el.get("lon") is not None else center.get("lon")
        if s_lat is None or s_lon is None:
            continue
        s_lat = float(s_lat)
        s_lon = float(s_lon)

        name = (tags.get("name") or tags.get("operator") or tags.get("brand") or "Medical Store / Pharmacy").strip()
        dedupe_key = f"{name.lower()}:{round(s_lat, 4)}:{round(s_lon, 4)}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        addr_parts = [
            tags.get("addr:housename"),
            tags.get("addr:street"),
            tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
            tags.get("addr:city") or tags.get("addr:town"),
            tags.get("addr:postcode"),
        ]
        address = ", ".join(p.strip() for p in addr_parts if p and str(p).strip())
        combined_text = " ".join(
            str(tags.get(k) or "") for k in ("name", "operator", "brand", "description")
        )
        is_jan_aushadhi = bool(JAN_AUSHADHI_RE.search(combined_text))