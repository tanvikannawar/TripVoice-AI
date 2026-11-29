
# TripVoice AI - Place Metadata Service

import requests
import json
from pathlib import Path

METADATA_CACHE_FILE = (
    Path(__file__).resolve().parent / "places_metadata_cache.json"
)


# --------------------------------
# METADATA CACHE FUNCTIONS
# --------------------------------

def load_metadata_cache():
    """Load previously saved attraction metadata."""

    if METADATA_CACHE_FILE.exists():
        try:
            with open(
                METADATA_CACHE_FILE,
                "r",
                encoding="utf-8"
            ) as file:
                data = json.load(file)

            if isinstance(data, dict):
                return data

        except (json.JSONDecodeError, OSError) as error:
            print("Metadata cache read error:", error)

    return {}


def save_metadata_cache(cache):
    """Save attraction metadata to a JSON file."""

    try:
        with open(
            METADATA_CACHE_FILE,
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                cache,
                file,
                ensure_ascii=False,
                indent=4
            )

        print("Metadata cache saved successfully.")

    except OSError as error:
        print("Metadata cache save error:", error)

def get_place_metadata(destination, limit=30):
    """
    Fetch tourist attractions with their categories,
    coordinates and importance scores.
    """

    if not destination.strip() or limit <= 0:
        return []
    
        # Check whether destination metadata is already saved
    destination_key = destination.strip().lower()
    cache = load_metadata_cache()

    if destination_key in cache:
        saved_places = cache[destination_key]

        if isinstance(saved_places, list) and saved_places:
            print(f"Using saved metadata for {destination}")
            return saved_places[:limit]
    
    headers = {
        "User-Agent": "TripVoiceAI-StudentProject/1.0"
    }

    # Step 1: Find destination coordinates
    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": destination,
                "format": "json",
                "limit": 1
            },
            headers=headers,
            timeout=10
        )

        response.raise_for_status()
        locations = response.json()

        if not locations:
            print("Destination not found.")
            return []

        latitude = float(locations[0]["lat"])
        longitude = float(locations[0]["lon"])

    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        print("Location lookup failed:", error)
        return []

    # Step 2: Fetch attractions with metadata
    query = f"""
    [out:json][timeout:20];
    (
        nwr["tourism"="attraction"](around:5000,{latitude},{longitude});
        nwr["tourism"="museum"](around:5000,{latitude},{longitude});
        nwr["historic"="monument"](around:5000,{latitude},{longitude});
        nwr["historic"="castle"](around:5000,{latitude},{longitude});
        nwr["leisure"="park"](around:5000,{latitude},{longitude});
        nwr["leisure"="garden"](around:5000,{latitude},{longitude});
        nwr["natural"="beach"](around:5000,{latitude},{longitude});
        nwr["tourism"="viewpoint"](around:5000,{latitude},{longitude});
    );
    out center tags;
    """

    servers = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://overpass-api.de/api/interpreter"
    ]

    data = None

    for server in servers:
        try:
            print("Trying:", server)

            response = requests.post(
                server,
                data={"data": query},
                headers=headers,
                timeout=25
            )

            response.raise_for_status()
            result = response.json()

            if isinstance(result, dict) and isinstance(
                result.get("elements"), list
            ):
                data = result
                break

        except (requests.RequestException, ValueError) as error:
            print("Server error:", error)

    if data is None:
        print("Could not retrieve attraction metadata.")
        return []

    # Step 3: Extract metadata
    places = []
    seen = set()

    for element in data.get("elements", []):
        tags = element.get("tags", {})
        name = tags.get("name")

        if not isinstance(name, str) or not name.strip():
            continue

        name = name.strip()

        if name.casefold() in seen:
            continue

        coordinates = element.get("center", element)
        place_lat = coordinates.get("lat")
        place_lon = coordinates.get("lon")

        if place_lat is None or place_lon is None:
            continue

        category = (
            tags.get("tourism")
            or tags.get("historic")
            or tags.get("leisure")
            or tags.get("natural")
            or "other"
        )

        score = 0

        if tags.get("tourism") == "attraction":
            score += 5
        if tags.get("tourism") == "museum":
            score += 5
        if tags.get("historic"):
            score += 4
        if tags.get("leisure") == "park":
            score += 3
        if tags.get("leisure") == "garden":
            score += 4
        if tags.get("natural") == "beach":
            score += 5
        if tags.get("wikipedia"):
            score += 4
        if tags.get("wikidata"):
            score += 3

        places.append({
            "name": name,
            "category": category,
            "latitude": float(place_lat),
            "longitude": float(place_lon),
            "score": score
        })

        seen.add(name.casefold())

    places.sort(
        key=lambda place: place["score"],
        reverse=True
    )

        # Save retrieved metadata for future requests
    if places:
        cache[destination_key] = places
        save_metadata_cache(cache)

    return places[:limit]