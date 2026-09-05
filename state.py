"""
TripGenie graph state schema.
"""

from typing import TypedDict, Literal, Annotated, Optional
import operator


class SearchResult(TypedDict):
    status: Literal["ok", "empty", "error"]
    data: Optional[dict]
    reason: Optional[str]


class DayWeather(TypedDict):
    date: str
    condition: str
    temp_high: int
    temp_low: int
    precipitation_chance: int
    is_forecast: bool


class DaySchedule(TypedDict):
    day: int
    date: str
    morning: str
    afternoon: str
    evening: str
    notes: str
    attractions_used: list[str]


class TripState(TypedDict):
    user_prompt: str
    destination: Optional[str]
    start_date: Optional[str]
    end_date: Optional[str]
    duration_days: Optional[int]
    interests: list[str]
    travelers: Optional[int]
    budget_level: str
    budget_amount: Optional[int]
    origin_city: Optional[str]
    currency: str
    transport_mode: str
    origin_airport_code: Optional[str]
    destination_airport_code: Optional[str]
    destination_lat: Optional[float]
    destination_lon: Optional[float]
    flights: SearchResult
    hotels: SearchResult
    attractions: SearchResult
    weather: list[DayWeather]
    availability_notes: str
    excluded_attractions: Annotated[list[str], operator.add]
    day_schedules: Annotated[list[DaySchedule], operator.add]
    current_day: int
    final_itinerary: Optional[dict]


def new_trip_state(user_prompt: str) -> TripState:
    return TripState(
        user_prompt=user_prompt,
        destination=None, start_date=None, end_date=None, duration_days=None,
        interests=[], travelers=None, budget_level="mid", origin_city=None,
        currency="INR",budget_amount=None, transport_mode="flight",
        origin_airport_code=None, destination_airport_code=None, destination_lat=None, destination_lon=None,
        flights=SearchResult(status="empty", data=None, reason=None),
        hotels=SearchResult(status="empty", data=None, reason=None),
        attractions=SearchResult(status="empty", data=None, reason=None),
        weather=[], availability_notes="",
        excluded_attractions=[], day_schedules=[], current_day=1,
        final_itinerary=None,
    )