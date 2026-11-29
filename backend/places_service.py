
import requests
import json
from pathlib import Path


# --------------------------------
# CACHE CONFIGURATION
# --------------------------------

CACHE_FILE = Path(__file__).resolve().parent / "places_cache.json"


def load_cache():
    """Load previously saved tourist places."""

    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as file:
                data = json.load(file)

            if isinstance(data, dict):
                return data

        except (json.JSONDecodeError, OSError):
            print("Could not read places cache.")

    return {}


def save_cache(cache):
    """Save tourist places for future requests."""

    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as file:
            json.dump(
                cache,
                file,
                ensure_ascii=False,
                indent=4
            )

    except OSError as e:
        print("Could not save places cache:", e)


# --------------------------------
# GET REAL TOURIST PLACES
# --------------------------------

def get_real_places(destination, limit=20):
    """
    Find real tourist attractions near a destination.

    Uses:
    1. Local cache
    2. Nominatim for coordinates
    3. Overpass API for attractions
    """

    destination_key = destination.strip().lower()

    if not destination_key or limit <= 0:
        return []

    # STEP 1: CHECK SAVED PLACES

    cache = load_cache()

    if destination_key in cache:
        saved_places = cache[destination_key]

        if isinstance(saved_places, list) and saved_places:
            print(f"Using saved places for {destination}")
            return saved_places[:limit]

    # STEP 2: FIND DESTINATION COORDINATES

    headers = {
        "User-Agent": "TripVoiceAI-StudentProject/1.0"
    }

    try:
        location_response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": destination,
                "format": "json",
                "limit": 1
            },
            headers=headers,
            timeout=10
        )

        location_response.raise_for_status()

        locations = location_response.json()

    except requests.exceptions.RequestException as e:
        print("Location search error:", e)
        return []

    except ValueError:
        print("Location search returned invalid data.")
        return []

    if not locations:
        print(f"Destination not found: {destination}")
        return []

    latitude = float(locations[0]["lat"])
    longitude = float(locations[0]["lon"])

    print(f"Destination found: {destination}")
    print(f"Coordinates: {latitude}, {longitude}")

    # STEP 3: OVERPASS SERVERS

    overpass_urls = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://overpass-api.de/api/interpreter"
    ]

    # STEP 4: LIGHTER TOURIST ATTRACTION QUERY

    query = f"""
    [out:json][timeout:20];
    (
      nwr["tourism"="attraction"](around:5000,{latitude},{longitude});
      nwr["tourism"="museum"](around:5000,{latitude},{longitude});
      nwr["historic"="castle"](around:5000,{latitude},{longitude});
      nwr["historic"="monument"](around:5000,{latitude},{longitude});
      nwr["tourism"="viewpoint"](around:5000,{latitude},{longitude});
      nwr["leisure"="park"](around:5000,{latitude},{longitude});
      nwr["leisure"="garden"](around:5000,{latitude},{longitude});
      nwr["natural"="beach"](around:5000,{latitude},{longitude});
      nwr["natural"="water"](around:5000,{latitude},{longitude});
    );
    out center tags;
    """

    # STEP 5: TRY OVERPASS SERVERS

    data = None

    for overpass_url in overpass_urls:

        try:
            print(f"Trying Overpass server: {overpass_url}")

            response = requests.post(
                overpass_url,
                data={"data": query},
                headers=headers,
                timeout=25
            )

            response.raise_for_status()

            if not response.text.strip():
                print("Overpass returned an empty response.")
                continue

            result_data = response.json()

            if not isinstance(result_data, dict):
                print("Overpass returned unexpected data.")
                continue

            data = result_data

            print("Overpass server responded successfully.")
            break

        except requests.exceptions.RequestException as e:
            print(f"Overpass server failed: {e}")

        except ValueError:
            print("Overpass server returned invalid JSON.")

    if data is None:
        print("All Overpass servers failed.")
        return []

    # STEP 6: EXTRACT AND RANK TOURIST PLACES

    places = []
    seen = set()

    for place in data.get("elements", []):

        tags = place.get("tags", {})
        name = tags.get("name")

        if not isinstance(name, str) or not name.strip():
            continue

        clean_name = name.strip()
        normalized_name = clean_name.casefold()

        if normalized_name in seen:
            continue

        seen.add(normalized_name)

        score = 0

        if tags.get("tourism") == "attraction":
            score += 5

        if tags.get("tourism") == "museum":
            score += 5

        if tags.get("historic"):
            score += 4

            if tags.get("tourism") == "viewpoint":
                score += 3

        # Give nature attractions category scores
        if tags.get("leisure") == "park":
            score += 3

        if tags.get("leisure") == "garden":
            score += 4

        if tags.get("natural") == "beach":
            score += 5

        if tags.get("natural") == "water":
            score += 2

        # Prioritize documented attractions
        if tags.get("wikipedia"):
            score += 4

        if tags.get("wikidata"):
            score += 3

        places.append({
            "name": clean_name,
            "score": score
        })

    places.sort(
        key=lambda place: place["score"],
        reverse=True
    )

    # Save up to 50 places, so later requests can
    # retrieve different numbers from the same cache.
    all_results = [
        place["name"]
        for place in places[:50]
    ]

    print(f"Found {len(all_results)} places for {destination}")

    # STEP 7: SAVE SUCCESSFUL RESULTS

    if all_results:
        cache[destination_key] = all_results
        save_cache(cache)

        print(f"Saved places for {destination} in cache.")

    # STEP 8: RETURN REQUESTED NUMBER OF PLACES

    return all_results[:limit]
