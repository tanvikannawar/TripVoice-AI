"""Find restaurants for the requested city and reuse successful searches."""

import hashlib
import json
import logging
import time
from math import cos, radians
from pathlib import Path

import requests

from backend.places_service import (
    city_cache_key,
    display_name,
    fetch_map_elements,
    get_city_coordinates,
    read_json_cache,
    write_json_cache,
)


logger = logging.getLogger(__name__)
CACHE_DIRECTORY = Path(__file__).with_name("restaurant_cache")
CACHE_FRESH_SECONDS = 24 * 60 * 60

DIET_LABELS = {
    "only": "vegetarian-only",
    "yes": "offers vegetarian options",
}

RESTAURANT_FILTERS = ('["amenity"="restaurant"]',)
VEGETARIAN_FILTERS = (
    '["amenity"="restaurant"]["diet:vegetarian"~"^(only|yes)$"]',
    '["amenity"="restaurant"]["diet:vegan"~"^(only|yes)$"][!"diet:vegetarian"]',
)


def _cache_path(city, vegetarian):
    # Keep the same cache keys as the previous restaurant service.
    key = json.dumps([city, vegetarian])
    return CACHE_DIRECTORY / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()}.json"


def _records_from(elements, latitude, longitude, vegetarian):
    restaurants = []
    longitude_scale = cos(radians(latitude))
    for element in elements:
        if not isinstance(element, dict) or not isinstance(element.get("tags"), dict):
            continue
        tags = element["tags"]
        name = display_name(tags)
        if not name or tags.get("amenity") != "restaurant":
            continue

        diet = tags.get("diet:vegetarian", tags.get("diet:vegan"))
        label = DIET_LABELS.get(diet)
        if vegetarian and label is None:
            continue

        position = element.get("center", element)
        try:
            north = float(position["lat"]) - latitude
            east = (float(position["lon"]) - longitude) * longitude_scale
        except (KeyError, TypeError, ValueError):
            continue

        priority = 0 if vegetarian and diet == "only" else 1
        restaurants.append((priority, north ** 2 + east ** 2, name, label))
    return restaurants


def _rank_restaurants(records):
    ranked = {}
    for _, _, name, label in sorted(records, key=lambda record: record[:2]):
        ranked.setdefault(name.casefold(), f"{name} ({label})" if label else name)
    return list(ranked.values())


def get_restaurant_suggestions(destination, vegetarian=False, limit=3):
    city = city_cache_key(destination)
    if not city or limit <= 0:
        return []

    path = _cache_path(city, vegetarian)
    saved = read_json_cache(path)
    saved_at = saved.get("saved_at", 0)
    saved_names = saved.get("restaurants")
    if not isinstance(saved_names, list) or not all(
        isinstance(name, str) and name.strip() for name in saved_names
    ):
        saved_names = []

    if (
        len(saved_names) >= limit
        and isinstance(saved_at, (int, float))
        and 0 <= time.time() - saved_at < CACHE_FRESH_SECONDS
    ):
        return saved_names[:limit]

    filters = VEGETARIAN_FILTERS if vegetarian else RESTAURANT_FILTERS
    records = []
    names = []
    try:
        latitude, longitude = get_city_coordinates(destination)
        for radius in (5000, 12000):
            elements = fetch_map_elements(filters, latitude, longitude, radius)
            records.extend(_records_from(elements, latitude, longitude, vegetarian))
            names = _rank_restaurants(records)
            if len(names) >= limit:
                break
    except (requests.RequestException, LookupError, TypeError, ValueError) as error:
        logger.warning("Restaurant lookup for %s: %s", destination, error)

    if names:
        write_json_cache(path, {"saved_at": time.time(), "restaurants": names[:50]})
        return names[:limit]
    return saved_names[:limit]
