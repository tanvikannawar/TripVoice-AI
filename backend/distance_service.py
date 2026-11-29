
import math


def calculate_distance(lat1, lon1, lat2, lon2):
    """
    Calculate straight-line distance between two
    geographical coordinates using the Haversine formula.

    Returns distance in kilometers.
    """

    earth_radius = 6371

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    latitude_difference = lat2 - lat1
    longitude_difference = lon2 - lon1

    a = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(longitude_difference / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    distance = earth_radius * c

    return round(distance, 2)


def optimize_place_order(places):
    """
    Arrange attractions using a nearest-neighbor approach.

    Starts with the first recommended attraction,
    then repeatedly chooses the closest unvisited place.
    """

    if not places:
        return []

    remaining_places = places.copy()
    optimized_places = [remaining_places.pop(0)]

    while remaining_places:

        current_place = optimized_places[-1]

        nearest_place = min(
            remaining_places,
            key=lambda place: calculate_distance(
                current_place["latitude"],
                current_place["longitude"],
                place["latitude"],
                place["longitude"]
            )
        )

        optimized_places.append(nearest_place)
        remaining_places.remove(nearest_place)

    return optimized_places
