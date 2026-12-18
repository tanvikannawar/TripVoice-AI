from functools import lru_cache
from unittest.mock import Mock

import requests
from fastapi.testclient import TestClient

from backend import main, places_service

client = TestClient(main.app)


def test_plan_trip_returns_generic_itinerary_when_overpass_times_out(
    monkeypatch, tmp_path
):
    # Use isolated temporary cache files.
    cache_file = tmp_path / "places_cache.json"
    metadata_cache_file = tmp_path / "places_metadata_cache.json"

    monkeypatch.setattr(
        places_service,
        "CACHE_FILE",
        cache_file,
    )

    monkeypatch.setattr(
        places_service,
        "METADATA_CACHE_FILE",
        metadata_cache_file,
    )

    # Isolate retry state from previous tests.
    monkeypatch.setattr(
        places_service,
        "_retry_after",
        {},
    )

    # Use a fresh in-memory geocoding cache for this test.
    monkeypatch.setattr(
        places_service,
        "_geocode_city",
        lru_cache(maxsize=128)(
            places_service._geocode_city.__wrapped__
        ),
    )

    monkeypatch.setattr(
        places_service,
        "_last_geocode_started",
        None,
    )

    # Nominatim successfully finds Jaipur.
    location_response = Mock()

    location_response.json.return_value = [
        {
            "lat": "26.9124",
            "lon": "75.7873",
        }
    ]

    lookup_location = Mock(
        return_value=location_response
    )

    # Simulate timeout for every Overpass request.
    overpass_request = Mock(
        side_effect=requests.exceptions.Timeout
    )

    monkeypatch.setattr(
        places_service.requests,
        "get",
        lookup_location,
    )

    monkeypatch.setattr(
        places_service.requests,
        "post",
        overpass_request,
    )

    # Isolate restaurant suggestions from this test.
    monkeypatch.setattr(
        main,
        "get_restaurant_suggestions",
        lambda *args, **kwargs: [],
    )

    # Send trip planning request.
    response = client.post(
        "/plan-trip",
        json={
            "source": "Pune",
            "destination": "Jaipur",
            "days": 1,
            "travellers": 2,
            "budget": 15000,
            "interests": ["heritage"],
        },
    )

    # Verify location lookup.
    assert lookup_location.call_count == 1

    # Verify all Overpass servers and one retry.
    expected_requests = len(
        places_service.OVERPASS_URLS
    ) + 1

    assert overpass_request.call_count == expected_requests

    # Verify successful fallback response.
    assert response.status_code == 200

    assert response.json()["itinerary"] == [
        {
            "day": 1,
            "destination": "Jaipur",
            "plan": [
                "Explore popular attractions in Jaipur",
                "Night: Try local food in Jaipur",
            ],
        }
    ]

    # Failed requests must not create cache files.
    assert not cache_file.exists()
    assert not metadata_cache_file.exists()