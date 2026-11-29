"""spool.core - shared foundation layer for all Phase 4+ spool features.

See docs/specs/phase4-core-architecture.md. Feature code imports from here
instead of touching HTTP/SQL/paths directly.
"""

from . import models, output, paths, sqlite_ro, tiers, checks
from .anki_connect import AnkiAccessError, AnkiConnectV1Client, AnkiConnectV6Client, DEFAULT_BASE_URL
from .anki_gateway import AnkiGateway
from .checks import Check, CheckContext, health_exit_code, run_checks
from .models import (
    CardRow,
    CheckResult,
    ColInfo,
    DeckRetention,
    DeckRow,
    ForecastDay,
    HealthReport,
    LeechHotspot,
    NoteRow,
    RevlogRow,
    Severity,
    StatsReport,
)
from .paths import Paths, default_paths

__all__ = [
    "models", "output", "paths", "sqlite_ro", "tiers", "checks",
    "AnkiAccessError", "AnkiConnectV1Client", "AnkiConnectV6Client", "DEFAULT_BASE_URL",
    "AnkiGateway",
    "Check", "CheckContext", "run_checks", "health_exit_code",
    "CardRow", "CheckResult", "ColInfo", "DeckRetention", "DeckRow", "ForecastDay",
    "HealthReport", "LeechHotspot", "NoteRow", "RevlogRow", "Severity", "StatsReport",
    "Paths", "default_paths",
]
