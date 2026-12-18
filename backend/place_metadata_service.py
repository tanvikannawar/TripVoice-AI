"""Compatibility imports for the attraction metadata and its saved results."""

from backend.places_service import (
    METADATA_CACHE_FILE,
    get_place_metadata,
    load_metadata_cache,
    save_metadata_cache,
)

__all__ = [
    "METADATA_CACHE_FILE",
    "get_place_metadata",
    "load_metadata_cache",
    "save_metadata_cache",
]
