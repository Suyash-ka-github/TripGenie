from backend.state import TripState, SearchResult
from backend.utils.serpapi_client import (
    search_hotels, search_attractions, search_flights,
    HOTEL_BUDGET_SHARE, FLIGHT_BUDGET_SHARE,
)
from backend.utils.weather_client import get_weather_plan


def search_flights_node(state: TripState) -> dict:
    if not state.get("origin_airport_code"):
        return {"flights": SearchResult(status="empty", data=None, reason="no_origin")}
    if not state.get("destination_airport_code"):
        return {"flights": SearchResult(status="empty", data=None, reason="no_destination_airport")}
    try:
        results = search_flights(
            origin_code=state["origin_airport_code"],
            dest_code=state["destination_airport_code"],
            outbound_date=state["start_date"],
            return_date=state["end_date"],
            currency=state["currency"],
        )
        if not results.get("best_flights") and not results.get("other_flights"):
            return {"flights": SearchResult(status="empty", data=None, reason="no_results")}
        return {"flights": SearchResult(status="ok", data=results, reason=None)}
    except Exception:
        return {"flights": SearchResult(status="error", data=None, reason="api_failure")}


def search_hotels_node(state: TripState) -> dict:
    try:
        results = search_hotels(
            destination=state["destination"], check_in=state["start_date"],
            check_out=state["end_date"], adults=state.get("travelers") or 1,
            currency=state["currency"], budget_level=state["budget_level"],
            budget_amount=state.get("budget_amount"),
            duration_days=state.get("duration_days"),
        )
        if not results.get("properties"):
            return {"hotels": SearchResult(status="empty", data=None, reason="budget")}
        return {"hotels": SearchResult(status="ok", data=results, reason=None)}
    except Exception:
        return {"hotels": SearchResult(status="error", data=None, reason="api_failure")}


def prune_places(attractions: list[dict]) -> list[dict]:
    return [
        {"name": r.get("title"), "rating": r.get("rating"), "reviews": r.get("reviews"),
         "location": r.get("location"), "description": (r.get("description") or "")[:200]}
        for r in attractions
    ]


def search_attractions_node(state: TripState) -> dict:
    try:
        raw = search_attractions(state["destination"])
        if not raw:
            return {"attractions": SearchResult(status="empty", data=None, reason="no_results")}
        return {"attractions": SearchResult(status="ok", data={"places": prune_places(raw)}, reason=None)}
    except Exception:
        return {"attractions": SearchResult(status="error", data=None, reason="api_failure")}


def search_weather_node(state: TripState) -> dict:
    if state.get("destination_lat") is None:
        return {"weather": []}
    try:
        return {"weather": get_weather_plan(
            lat=state["destination_lat"], lon=state["destination_lon"],
            start_date=state["start_date"], end_date=state["end_date"],
        )}
    except Exception:
        return {"weather": []}


def _cheapest_flight_price(flights_data: dict) -> float | None:
    options = (flights_data.get("best_flights") or []) + (flights_data.get("other_flights") or [])
    prices = [o["price"] for o in options if o.get("price")]
    return min(prices) if prices else None


def build_availability_notes(state: TripState) -> dict:
    notes = []

    if state["flights"]["status"] != "ok":
        if state["flights"].get("reason") == "no_origin":
            notes.append("No origin city was given, so flight options weren't searched.")
        else:
            notes.append("No flight options were found for these dates -- mention this so the user checks manually.")
    elif state.get("budget_amount"):
        flight_budget = state["budget_amount"] * FLIGHT_BUDGET_SHARE
        cheapest = _cheapest_flight_price(state["flights"]["data"])
        if cheapest and cheapest > flight_budget:
            notes.append(
                f"The cheapest flight found ({cheapest} {state['currency']}) is above the roughly "
                f"{round(flight_budget)} {state['currency']} that would typically be earmarked for flights "
                f"out of a {state['budget_amount']} {state['currency']} total trip budget -- mention this "
                "so the user can decide whether to adjust dates, budget, or accept the higher flight cost."
            )

    if state["hotels"]["status"] != "ok":
        if state["hotels"].get("reason") == "budget":
            if state.get("budget_amount") and state.get("duration_days"):
                per_night = round((state["budget_amount"] * HOTEL_BUDGET_SHARE) / state["duration_days"])
                notes.append(
                    f"No hotels were found under roughly {per_night} {state['currency']}/night "
                    f"(the lodging share of a {state['budget_amount']} {state['currency']} total budget "
                    f"over {state['duration_days']} nights) -- mention this so the user knows to widen "
                    "the budget or search separately."
                )
            else:
                notes.append(
                    f"No hotels were found matching the {state['budget_level']} budget for this destination -- "
                    "mention this specifically, so the user knows to either widen their budget or search separately."
                )
        else:
            notes.append("Hotel search failed -- mention that hotel options couldn't be retrieved right now.")

    if state["attractions"]["status"] != "ok":
        notes.append("No specific attraction data was found for this destination. Be honest about this rather than inventing attractions.")

    if not state["weather"]:
        notes.append("Weather data wasn't available -- skip weather-based scheduling advice for this trip.")

    availability_notes = "\n".join(notes) if notes else "All data sources returned results normally."
    return {"availability_notes": availability_notes}
