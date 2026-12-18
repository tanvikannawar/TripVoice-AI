from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from backend.place_metadata_service import get_place_metadata
from backend.places_service import get_real_places
from backend.recommendation_service import (
    recommend_places,
    recommend_places_with_metadata,
)
from backend.restaurant_service import get_restaurant_suggestions


def get_food_preferences(interests: list[str]) -> tuple[bool, bool]:
    normalized_interests = [interest.casefold() for interest in interests]

    vegetarian = any(
        "vegetarian" in interest for interest in normalized_interests
    )
    wants_food = vegetarian or any(
        "food" in interest or "restaurant" in interest
        for interest in normalized_interests
    )

    return vegetarian, wants_food


def get_recommended_attractions(
    destination: str,
    interests: list[str],
    limit: int,
) -> list[str]:
    real_places = get_real_places(destination, 50)
    metadata_places = get_place_metadata(destination, 50)

    if metadata_places:
        metadata_recommendations = recommend_places_with_metadata(
            metadata_places,
            interests,
            limit=limit,
        )
        recommended_places = [
            place["name"] for place in metadata_recommendations
        ]
        additional_places = [place["name"] for place in metadata_places]
    else:
        recommended_places = recommend_places(
            real_places,
            interests,
            limit=limit,
        )
        additional_places = []

    attractions = []
    seen = set()

    for name in [*recommended_places, *additional_places, *real_places]:
        name = name.strip()
        key = name.casefold().replace("’", "'")

        if not key or key in seen:
            continue

        if key.startswith(("use other one", "doesn't exist", "does not exist")):
            continue

        attractions.append(name)
        seen.add(key)

        if len(attractions) == limit:
            break

        english_place_names = {
        "माहीम किल्ला": "Mahim Fort",
        "माहिम किल्ला": "Mahim Fort",
        "सायन किल्ला": "Sion Fort",
        "मातोश्री टॉवर": "Matoshree Tower",
    }

    return [
        english_place_names.get(" ".join(name.split()), name)
        for name in attractions
    ]


app = FastAPI(
    title="TripVoice AI",
    description="Voice-based travel planning and assistance system",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TripRequest(BaseModel):
    source: str
    destination: str
    days: int = Field(gt=0)
    travellers: int = Field(gt=0)
    budget: float = Field(gt=0)
    interests: list[str]

    @field_validator("destination")
    @classmethod
    def validate_destination(cls, value: str) -> str:
        destination = value.strip()

        if not destination:
            raise ValueError("Destination cannot be blank.")

        return destination


@app.get("/")
def home():
    return {
        "project": "TripVoice AI",
        "status": "Running",
        "message": "Welcome to TripVoice AI!",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/destination-suggestions")
def destination_suggestions(
    destination: Annotated[str, Query(min_length=1, pattern=r"\S")],
    interests: Annotated[list[str] | None, Query()] = None,
):
    destination = destination.strip()
    interests = interests or []
    vegetarian, _ = get_food_preferences(interests)

    attractions = get_recommended_attractions(
        destination,
        interests,
        limit=5,
    )
    restaurants = get_restaurant_suggestions(
        destination,
        vegetarian=vegetarian,
        limit=3,
    )

    response = {
        "attractions": attractions,
        "restaurants": restaurants,
    }

    if not attractions and not restaurants:
        response["message"] = (
            f"No results found for {destination}. "
            "Try a city name like Jaipur or Udaipur."
        )

    return response


@app.post("/plan-trip")
def plan_trip(trip: TripRequest):
    recommended_places = get_recommended_attractions(
        trip.destination,
        trip.interests,
        limit=20,
    )

    budget_per_person = trip.budget / trip.travellers
    daily_budget = trip.budget / trip.days

    budget_breakdown = {
        "transport": round(trip.budget * 0.25, 2),
        "stay": round(trip.budget * 0.35, 2),
        "food": round(trip.budget * 0.20, 2),
        "activities": round(trip.budget * 0.12, 2),
        "emergency_reserve": round(trip.budget * 0.08, 2),
    }

    vegetarian, wants_food = get_food_preferences(trip.interests)

    restaurants = []
    if wants_food:
        restaurants = get_restaurant_suggestions(
            trip.destination,
            vegetarian=vegetarian,
        )

    itinerary = []
    time_slots = ["Morning", "Afternoon", "Evening"]

    for day in range(1, trip.days + 1):
        start_index = (day - 1) * 3
        day_places = recommended_places[start_index:start_index + 3]

        plan = [
            f"{time_slot}: Visit {place}"
            for time_slot, place in zip(time_slots, day_places)
        ]

        if not day_places:
            plan.append(f"Explore popular attractions in {trip.destination}")

        if restaurants:
            restaurant = restaurants[(day - 1) % len(restaurants)]
            plan.append(f"Night: Suggested restaurant: {restaurant}")
        elif wants_food:
            preference = "vegetarian " if vegetarian else ""
            plan.append(
                f"Night: No {preference}restaurant suggestions available "
                f"for {trip.destination} right now."
            )
        else:
            plan.append(f"Night: Try local food in {trip.destination}")

        itinerary.append({
            "day": day,
            "destination": trip.destination,
            "plan": plan,
        })

    return {
        "message": "Trip successfully planned!",
        "trip": {
            "source": trip.source,
            "destination": trip.destination,
            "days": trip.days,
            "travellers": trip.travellers,
            "total_budget": trip.budget,
            "budget_per_person": round(budget_per_person, 2),
            "estimated_daily_budget": round(daily_budget, 2),
            "interests": trip.interests,
        },
        "budget_breakdown": budget_breakdown,
        "itinerary": itinerary,
    }