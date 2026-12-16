"""Skyfield-backed astronomy for LunaTicK charts.

Positions are apparent geocentric longitudes on the true ecliptic and equinox
of date, which is the frame the tropical zodiac is measured in. The JPL DE421
ephemeris covers 1899-07-29 through 2053-10-08; outside that span, or when the
ephemeris cannot be loaded, every function returns None so callers can fall
back to Swiss Ephemeris. No birth data ever leaves the server: the only network
access is the one-time public ephemeris download.

Astronomical accuracy says where the bodies were; it is not evidence for any
astrological interpretation.
"""

from __future__ import annotations

import math
import os
from datetime import datetime, timezone

try:  # Streamlit caches the 17 MB ephemeris across reruns and sessions.
    import streamlit as st

    _cache_resource = getattr(st, "cache_resource", None)
except Exception:  # pragma: no cover - plain-script use
    _cache_resource = None

EPHEMERIS_FILE = "de421.bsp"
DATA_DIR = os.environ.get("LUNATICK_SKYFIELD_DIR", ".skyfield-data")
# DE421 coverage, kept a day inside the file's segment bounds.
COVERAGE_START = datetime(1899, 7, 30, tzinfo=timezone.utc)
COVERAGE_END = datetime(2053, 10, 7, tzinfo=timezone.utc)

BODY_TARGETS = {
    "Sun": "sun",
    "Moon": "moon",
    "Mercury": "mercury",
    "Venus": "venus",
    "Mars": "mars",
    "Jupiter": "jupiter barycenter",
    "Saturn": "saturn barycenter",
    "Uranus": "uranus barycenter",
    "Neptune": "neptune barycenter",
    "Pluto": "pluto barycenter",
}


def _load_ephemeris_uncached():
    """Return (timescale, ephemeris) or None when Skyfield is unavailable."""
    try:
        from skyfield.api import Loader

        os.makedirs(DATA_DIR, exist_ok=True)
        loader = Loader(DATA_DIR, verbose=False)
        # builtin=True uses Skyfield's bundled Delta T / leap-second tables, so
        # only the ephemeris itself is ever downloaded.
        return loader.timescale(builtin=True), loader(EPHEMERIS_FILE)
    except Exception:
        return None


if _cache_resource is not None:
    _load_ephemeris = _cache_resource(show_spinner="Loading planetary ephemeris...")(_load_ephemeris_uncached)
else:  # pragma: no cover
    _ONCE: dict = {}

    def _load_ephemeris():
        if "value" not in _ONCE:
            _ONCE["value"] = _load_ephemeris_uncached()
        return _ONCE["value"]


def _as_utc(dt: datetime) -> datetime | None:
    if dt.tzinfo is None:
        return None  # Refuse naive times: a missing zone silently shifts charts.
    dt = dt.astimezone(timezone.utc)
    if not (COVERAGE_START <= dt <= COVERAGE_END):
        return None
    return dt


def _skyfield_time(ts, dt_utc: datetime):
    """Treat the civil UTC clock reading as UT1.

    Before 1972 civil time tracked mean solar time (UT), but Skyfield's UTC
    scale back-extrapolates leap seconds, which puts 1905 off by about 37 s
    and moves a fast Ascendant by up to a degree. Treating civil time as UT1
    matches Swiss Ephemeris and stays within 0.9 s after 1972.
    """
    seconds = dt_utc.hour * 3600 + dt_utc.minute * 60 + dt_utc.second + dt_utc.microsecond / 1e6
    return ts.ut1(dt_utc.year, dt_utc.month, dt_utc.day, 0, 0, seconds)


def ecliptic_longitudes(dt: datetime, bodies: tuple[str, ...] | None = None) -> dict[str, float] | None:
    """Apparent geocentric ecliptic-of-date longitudes in degrees, or None."""
    dt_utc = _as_utc(dt)
    loaded = _load_ephemeris() if dt_utc is not None else None
    if not loaded:
        return None
    try:
        from skyfield.framelib import ecliptic_frame

        ts, eph = loaded
        t = _skyfield_time(ts, dt_utc)
        earth = eph["earth"].at(t)
        out = {}
        for name in bodies or tuple(BODY_TARGETS):
            _lat, lon, _dist = earth.observe(eph[BODY_TARGETS[name]]).apparent().frame_latlon(ecliptic_frame)
            out[name] = float(lon.degrees) % 360.0
        return out
    except Exception:
        return None


def ascendant_longitude(dt: datetime, lat: float, lon: float) -> float | None:
    """Ecliptic longitude rising on the eastern horizon, in degrees, or None.

    Uses Skyfield's apparent sidereal time and the true obliquity of date.
    The atan2 branch is checked against Swiss Ephemeris in
    test_skyfield_astro.py. Polar latitudes (|lat| > 66) are refused because
    the Ascendant is ill-defined there.
    """
    dt_utc = _as_utc(dt)
    if dt_utc is None or abs(float(lat)) > 66.0:
        return None
    loaded = _load_ephemeris()
    if not loaded:
        return None
    try:
        from skyfield.nutationlib import iau2000a_radians, mean_obliquity

        ts, _eph = loaded
        t = _skyfield_time(ts, dt_utc)
        _dpsi, deps = iau2000a_radians(t)
        eps = math.radians(mean_obliquity(t.tdb) / 3600.0) + float(deps)
        ramc = math.radians((float(t.gast) * 15.0 + float(lon)) % 360.0)
        phi = math.radians(float(lat))
        asc = math.degrees(math.atan2(
            math.cos(ramc),
            -(math.sin(ramc) * math.cos(eps) + math.tan(phi) * math.sin(eps)),
        ))
        return asc % 360.0
    except Exception:
        return None


def whole_sign_house(body_longitude: float, ascendant_longitude_deg: float) -> int:
    """Whole Sign house (1-12): the Ascendant's sign is the entire first house."""
    return (int((body_longitude % 360.0) // 30) - int((ascendant_longitude_deg % 360.0) // 30)) % 12 + 1
