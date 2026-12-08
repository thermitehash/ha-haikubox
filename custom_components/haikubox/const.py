"""Constants for the Haikubox integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "haikubox"
API_BASE: Final = "https://api.haikubox.com"

CONF_SERIAL: Final = "serial"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_SCAN_INTERVAL: Final = 5  # minutes
MIN_SCAN_INTERVAL: Final = 2
MAX_SCAN_INTERVAL: Final = 60

# The detections endpoint looks back at most 24 hours.
MAX_LOOKBACK_HOURS: Final = 24
# The yearly list changes slowly; read it at most this often (seconds).
YEARLY_REFRESH: Final = 3600
# Never fire more than this many events from one poll (after downtime).
MAX_EVENTS_PER_POLL: Final = 25

EVENT_DETECTED: Final = "detected"
EVENT_FIRST_TODAY: Final = "first_today"
EVENT_NEW_SPECIES: Final = "new_species"
EVENT_TYPES: Final = [EVENT_DETECTED, EVENT_FIRST_TODAY, EVENT_NEW_SPECIES]

STORAGE_VERSION: Final = 1
