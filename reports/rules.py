"""Member 4: the rules for community weather reports.

Plain Python with no Django imports, so every rule can be tested on its own. The
views use these to check what people send and to find reports near a place.
"""
import math
import time
from datetime import timedelta

REPORT_TYPES = ('clear', 'rain', 'heavyRain', 'waterlogging', 'storm', 'fog', 'heat', 'dust')
REPORT_LIFETIME = timedelta(hours=6)
MAX_NOTE = 140
MAX_NAME = 24
MAX_PLACE = 60
MAX_STORED = 500
DEFAULT_RADIUS_KM = 100
MAX_RADIUS_KM = 3000
EARTH_KM = 6371


def to_number(value):
    """A finite number from a JSON value or a query string, or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def clean_text(value, limit):
    """Collapses runs of spaces and line breaks, trims, and cuts to `limit` characters."""
    text = '' if value is None else str(value)
    return ' '.join(text.split())[:limit]


def validate_report(data):
    """Checks a new report. Returns (fields, None) when it is valid, else (None, error).

    The location is rounded to 2 decimal places (about 1 km), so a report does not
    reveal exactly where someone is.
    """
    if not isinstance(data, dict) or data.get('type') not in REPORT_TYPES:
        return None, 'Unknown report type'
    lat = to_number(data.get('lat'))
    lon = to_number(data.get('lon'))
    if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
        return None, 'Invalid location'
    return {
        'kind': data['type'],
        'note': clean_text(data.get('note'), MAX_NOTE),
        'name': clean_text(data.get('name'), MAX_NAME),
        'place': clean_text(data.get('place'), MAX_PLACE),
        'lat': round(lat, 2),
        'lon': round(lon, 2),
    }, None


def parse_radius(value):
    """Search radius in km: 100 when missing, never more than 3,000."""
    radius = to_number(value)
    return min(radius, MAX_RADIUS_KM) if radius else DEFAULT_RADIUS_KM


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two points (the haversine formula)."""
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    h = math.sin(d_lat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(h))


class RateLimiter:
    """Allows each address `limit` requests in any `window_seconds`."""

    def __init__(self, limit=6, window_seconds=60):
        self.limit = limit
        self.window = window_seconds
        self.hits = {}

    def allow(self, key, now=None):
        now = time.monotonic() if now is None else now
        recent = [t for t in self.hits.get(key, []) if now - t < self.window]
        allowed = len(recent) < self.limit
        if allowed:
            recent.append(now)
        self.hits[key] = recent
        return allowed

    def reset(self):
        self.hits.clear()
