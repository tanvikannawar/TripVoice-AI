from unittest.mock import Mock

import requests
from fastapi.testclient import TestClient

from backend import main, places_service

client = TestClient(main.app)


def test_plan_trip_returns_generic_itinerary_when_overpass_times_out(
    monkeypatch, tmp_path
):
    cache_file = tmp_path / "places_cache.json"
    monkeypatch.setattr(places_service, "CACHE_FILE", cache_file)

    # Nominatim finds Jaipur successfully.
    location_response = Mock()
    location_response.json.return_value = [
        {"lat": "26.9124", "lon": "75.7873"}
    ]
    lookup_location = Mock(return_value=location_response)

    # Every Overpass request times out immediately.
    overpass_request = Mock(side_effect=requests.exceptions.Timeout)
    monkeypatch.setattr(places_service.requests, "get", lookup_location)
    monkeypatch.setattr(places_service.requests, "post", overpass_request)
    monkeypatch.setattr(main, "get_place_metadata", lambda *_: [])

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

    assert lookup_location.call_count == 1
    assert overpass_request.call_count == 3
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
    assert not cache_file.exists()