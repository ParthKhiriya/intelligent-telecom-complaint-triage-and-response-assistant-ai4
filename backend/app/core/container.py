# Owner: M1 (Platform)
"""Factory / dependency-injection root: reads Settings and builds the concrete classes (Step 1d, extended in Steps 2-4).
Swap point: "use technology B" = write one class + change one value in .env."""
from __future__ import annotations

from app.core.config import Settings


def build_services(settings: Settings):
    raise NotImplementedError("M1 (Step 1d): implement build_services")
