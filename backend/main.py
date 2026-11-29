from typing import List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from backend.place_metadata_service import get_place_metadata
from backend.places_service import get_real_places
from backend.recommendation_service import (
    recommend_places,
    recommend_places_with_metadata,
)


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
    interests: List[str]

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


@app.post("/plan-trip")
def plan_trip(trip: TripRequest):
    real_places = get_real_places(trip.destination, 50)
    print("PLACES BEFORE RECOMMENDATION:", real_places)

    metadata_places = get_place_metadata(trip.destination, 50)

    if metadata_places:
        metadata_recommendations = recommend_places_with_metadata(
            metadata_places,
            trip.interests,
            limit=20,
        )
        recommended_places = [
            place["name"] for place in metadata_recommendations
        ]
    else:
        recommended_places = recommend_places(
            real_places,
            trip.interests,
            limit=20,
        )

    if not recommended_places:
        recommended_places = real_places[:20]

    print("RECOMMENDED PLACES:", recommended_places)

    budget_per_person = trip.budget / trip.travellers
    daily_budget = trip.budget / trip.days

    budget_breakdown = {
        "transport": round(trip.budget * 0.25, 2),
        "stay": round(trip.budget * 0.35, 2),
        "food": round(trip.budget * 0.20, 2),
        "activities": round(trip.budget * 0.12, 2),
        "emergency_reserve": round(trip.budget * 0.08, 2),
    }

    itinerary = []
    time_slots = ["Morning", "Afternoon", "Evening"]

    for day in range(1, trip.days + 1):
        start_index = (day - 1) * 3
        day_places = recommended_places[start_index:start_index + 3]

        plan = []
        for index, place in enumerate(day_places):
            plan.append(f"{time_slots[index]}: Visit {place}")

        if not day_places:
            plan.append(f"Explore popular attractions in {trip.destination}")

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