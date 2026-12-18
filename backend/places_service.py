"""Find named OpenStreetMap attractions for the requested destination."""

import json
import logging
import os
import time
from functools import lru_cache
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import requests


logger = logging.getLogger(__name__)

HEADERS = {"User-Agent": "TripVoiceAI-StudentProject/1.0"}
NOMINATIM_URL = os.getenv(
    "TRIPVOICE_NOMINATIM_URL", "https://nominatim.openstreetmap.org/search"
)
OVERPASS_URLS = tuple(
    url.strip()
    for url in os.getenv(
        "TRIPVOICE_OVERPASS_URLS",
        "https://overpass-api.de/api/interpreter,"
        "https://overpass.kumi.systems/api/interpreter,"
        "https://overpass.private.coffee/api/interpreter,"
        "https://maps.vk.com/osm/tools/overpass/api/interpreter",
    ).split(",")
    if url.strip()
)

CACHE_FILE = Path(__file__).with_name("places_cache.json")
METADATA_CACHE_FILE = Path(__file__).with_name("places_metadata_cache.json")
_cache_lock = Lock()
_geocode_lock = Lock()
_last_geocode_started = None
_retry_after = {}

ATTRACTION_SCORES = {
    "tourism": {
        "attraction": 5, "museum": 6, "gallery": 5, "viewpoint": 5,
        "zoo": 5, "aquarium": 5, "theme_park": 5,
    },
    "historic": {"castle": 7, "monument": 6, "archaeological_site": 6},
    "leisure": {"park": 3, "garden": 4, "nature_reserve": 6},
    "natural": {"beach": 6, "water": 2},
    "amenity": {"marketplace": 3, "place_of_worship": 5},
}

ATTRACTION_FILTERS = (
    '["tourism"~"^(attraction|museum|gallery|viewpoint|zoo|aquarium|theme_park)$"]',
    '["historic"~"^(castle|monument|archaeological_site)$"]',
    '["leisure"~"^(park|garden|nature_reserve)$"]',
    '["natural"~"^(beach|water)$"]',
    '["amenity"="marketplace"]',
    '["amenity"="place_of_worship"]["wikidata"]',
    '["amenity"="place_of_worship"]["wikipedia"]',
)


def city_cache_key(destination):
    return " ".join(destination.split()).casefold()


def read_json_cache(path):
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        logger.warning("Could not read %s: %s", path.name, error)
        return {}
    return content if isinstance(content, dict) else {}


def write_json_cache(path, content):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary = Path(file.name)
            json.dump(content, file, ensure_ascii=False)
        temporary.replace(path)
    except OSError as error:
        logger.warning("Could not save %s: %s", path.name, error)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                logger.warning("Could not remove temporary cache: %s", error)


def load_cache():
    return read_json_cache(CACHE_FILE)


def save_cache(cache):
    with _cache_lock:
        write_json_cache(CACHE_FILE, cache)


def load_metadata_cache():
    return read_json_cache(METADATA_CACHE_FILE)


def save_metadata_cache(cache):
    with _cache_lock:
        write_json_cache(METADATA_CACHE_FILE, cache)


def _remember_city(path, city, result):
    with _cache_lock:
        cache = read_json_cache(path)
        cache[city] = result
        write_json_cache(path, cache)


def _coordinate_pair(lat, lon):
    latitude, longitude = float(lat), float(lon)
    if not (
        isfinite(latitude)
        and isfinite(longitude)
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    ):
        raise ValueError("Invalid map coordinates")
    return latitude, longitude


@lru_cache(maxsize=128)
def _geocode_city(city):
    global _last_geocode_started

    if _last_geocode_started is not None:
        wait = 1.0 - (time.monotonic() - _last_geocode_started)
        if wait > 0:
            time.sleep(wait)

    _last_geocode_started = time.monotonic()
    response = requests.get(
        NOMINATIM_URL,
        params={
            "q": city,
            "format": "jsonv2",
            "limit": 1,
        },
        headers=HEADERS,
        timeout=(3, 6),
    )
    response.raise_for_status()
    locations = response.json()
    if not isinstance(locations, list):
        raise ValueError("Unexpected city lookup response")
    if not locations:
        raise LookupError("Place not found. Try adding the state and country.")
    return _coordinate_pair(locations[0]["lat"], locations[0]["lon"])


def get_city_coordinates(destination):
    # Reuse one geocoding result for the attraction and restaurant searches.
    with _geocode_lock:
        return _geocode_city(city_cache_key(destination))


def _overpass_response(url, query):
    response = requests.post(
        url, data={"data": query}, headers=HEADERS, timeout=(3, 9)
    )
    response.raise_for_status()
    payload = response.json()

    if not isinstance(payload, dict) or not isinstance(
        payload.get("elements"), list
    ):
        raise ValueError("Unexpected Overpass response")
    if payload.get("remark"):
        raise ValueError(str(payload["remark"]))
    return payload["elements"]


def fetch_map_elements(filters, latitude, longitude, radius):
    selectors = "\n".join(
        f'  nwr["name"]{filters_for_place}(around:{radius},{latitude},{longitude});'
        for filters_for_place in filters
    )
    query = f"[out:json][timeout:7];\n(\n{selectors}\n);\nout body center;"

    timed_out_url = None
    for url in OVERPASS_URLS:
        try:
            return _overpass_response(url, query)
        except requests.Timeout as error:
            timed_out_url = timed_out_url or url
            logger.warning("Map lookup timed out on %s: %s", url, error)
        except (requests.RequestException, ValueError) as error:
            logger.warning("Map lookup failed on %s: %s", url, error)

    if timed_out_url:
        try:
            return _overpass_response(timed_out_url, query)
        except (requests.RequestException, ValueError) as error:
            logger.warning("Map lookup retry failed: %s", error)

    raise requests.RequestException("Place data providers were unavailable")


def display_name(tags):
    for key in ("name:en", "name"):
        value = tags.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _usable_attraction_name(name):
    return not name.casefold().replace("’", "'").startswith(
        ("use other one", "doesn't exist", "does not exist")
    )


def _attractions_from(elements):
    places = []
    for element in elements:
        if not isinstance(element, dict) or not isinstance(element.get("tags"), dict):
            continue
        tags = element["tags"]
        name = display_name(tags)
        if not name or not _usable_attraction_name(name):
            continue
        if tags.get("access") in ("private", "no"):
            continue

        coordinates = element.get("center", element)
        try:
            latitude, longitude = _coordinate_pair(
                coordinates["lat"], coordinates["lon"]
            )
        except (KeyError, TypeError, ValueError):
            continue

        for group, scores in ATTRACTION_SCORES.items():
            category = tags.get(group)
            if isinstance(category, str) and category in scores:
                score = scores[category]
                break
        else:
            continue
        if tags.get("wikipedia"):
            score += 5
        if tags.get("wikidata"):
            score += 4
        places.append({
            "name": name,
            "category": category,
            "latitude": latitude,
            "longitude": longitude,
            "score": score,
        })
    return places


def _rank_attractions(places):
    named_places = {}
    for place in sorted(places, key=lambda item: item["score"], reverse=True):
        named_places.setdefault(place["name"].casefold(), place)
    return list(named_places.values())


def get_place_metadata(destination, limit=30):
    city = city_cache_key(destination)
    if not city or limit <= 0:
        return []

    saved = load_metadata_cache().get(city)
    if isinstance(saved, list) and saved:
        places = [
            place for place in saved
            if isinstance(place, dict) and isinstance(place.get("name"), str)
            and place["name"].strip() and _usable_attraction_name(place["name"])
        ]
        if places:
            return places[:limit]

    with _cache_lock:
        now = time.monotonic()
        for key in [key for key, expiry in _retry_after.items() if expiry <= now]:
            del _retry_after[key]
        if city in _retry_after:
            return []

    places = []
    try:
        latitude, longitude = get_city_coordinates(destination)
        for radius in (5000, 12000, 25000):
            elements = fetch_map_elements(
                ATTRACTION_FILTERS, latitude, longitude, radius
            )
            places = _rank_attractions([*places, *_attractions_from(elements)])
            if len(places) >= 9:
                break
    except (requests.RequestException, LookupError, TypeError, ValueError) as error:
        logger.warning("Attraction lookup for %s: %s", destination, error)

    if places:
        _remember_city(METADATA_CACHE_FILE, city, places[:50])
    else:
        # The trip's metadata and name lookups share this result.
        with _cache_lock:
            _retry_after[city] = time.monotonic() + 30
    return places[:min(limit, 50)]


def get_real_places(destination, limit=20):
    city = city_cache_key(destination)
    if not city or limit <= 0:
        return []

    saved = load_cache().get(city)
    if isinstance(saved, list) and saved:
        names = [
            name for name in saved
            if isinstance(name, str) and name.strip() and _usable_attraction_name(name)
        ]
        if names:
            return names[:limit]

    return [place["name"] for place in get_place_metadata(destination, limit)]