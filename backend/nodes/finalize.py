from backend.state import TripState
from backend.utils.llm import call_llm, parse_json_response


HOTEL_SELECTION_PROMPT = """Pick the single best hotel for this traveler from the options below.

User interests: {interests}
Budget level: {budget_level}
Currency: {currency}

Hotel options (already filtered to fit the budget):
{hotel_options}

Consider how each hotel's amenities and rating might suit the user's stated
interests (e.g. a pool or spa for relaxation, central/beach location for
sightseeing, family amenities if relevant) alongside overall value (rating
vs price). If interests are empty or generic, just balance rating and price.

Return JSON exactly in this shape:
{{
  "selected_index": integer,
  "reason": "string, one sentence on why this hotel fits this traveler"
}}
No text outside the JSON object.
"""


def _select_best_hotel(properties: list[dict], interests: list[str], budget_level: str, currency: str) -> dict:
    top5 = properties[:5]

    options_block = "\n".join(
        f"{i}. {p.get('name', 'Unknown')} -- "
        f"{(p.get('rate_per_night') or {}).get('lowest', 'price unknown')}/night, "
        f"{p.get('overall_rating', 'no rating')} rating, "
        f"amenities: {', '.join(p.get('amenities', [])[:6]) or 'none listed'}"
        for i, p in enumerate(top5)
    )

    prompt = HOTEL_SELECTION_PROMPT.format(
        interests=", ".join(interests) if interests else "no specific interests given",
        budget_level=budget_level,
        currency=currency,
        hotel_options=options_block,
    )

    try:
        raw = call_llm(prompt, provider="gemini", json_mode=True, temperature=0.3)
        parsed = parse_json_response(raw)
        idx = parsed.get("selected_index", 0)
        if not isinstance(idx, int) or idx < 0 or idx >= len(top5):
            return {"hotel": top5[0], "reason": ""}
        return {"hotel": top5[idx], "reason": parsed.get("reason", "")}
    except Exception:
        return {"hotel": top5[0], "reason": ""}


def _format_flight_summary(state: TripState) -> str:
    flights = state["flights"]
    if flights["status"] != "ok":
        reason = flights.get("reason")
        if reason == "no_origin":
            return "No origin city was given, so flights weren't searched -- add one if you'd like flight options."
        if reason == "no_destination_airport":
            return "Couldn't resolve an airport for this destination -- worth checking flight options manually."
        if reason == "no_results":
            return "No flight options were found for these dates -- worth checking directly closer to travel."
        return "Flight search didn't return results right now -- worth checking manually."

    data = flights["data"]
    best = (data.get("best_flights") or data.get("other_flights") or [None])[0]
    if not best:
        return "Flight data came back but was empty -- worth checking manually."

    price = best.get("price")
    airline = None
    legs = best.get("flights") or []
    if legs:
        airline = legs[0].get("airline")

    price_str = f"{price} {state['currency']}" if price else "price unavailable"
    airline_str = f", {airline}" if airline else ""
    return f"Found flights from {state['origin_city']} to {state['destination']} starting around {price_str}{airline_str}."


def _format_hotel_summary(state: TripState) -> str:
    hotels = state["hotels"]
    if hotels["status"] != "ok":
        if hotels.get("reason") == "budget":
            return (
                f"No hotels were found matching the {state['budget_level']} budget for this destination -- "
                "you may want to widen the budget or search separately."
            )
        return "Hotel search didn't return results right now -- worth checking manually."

    properties = hotels["data"].get("properties") or []
    if not properties:
        return "Hotel data came back but was empty -- worth checking manually."

    selection = _select_best_hotel(properties, state["interests"], state["budget_level"], state["currency"])
    top = selection["hotel"]
    reason = selection["reason"]

    name = top.get("name", "a hotel")
    rate = (top.get("rate_per_night") or {}).get("lowest")
    rating = top.get("overall_rating") or top.get("rating")

    rate_str = f"around {rate}/night" if rate else "price unavailable"
    rating_str = f", {rating} rating" if rating else ""
    reason_str = f" {reason}" if reason else ""
    return f"{name} -- {rate_str}{rating_str}, within your {state['budget_level']} budget.{reason_str}"


def _closing_notes(state: TripState) -> str:
    if state["attractions"]["status"] != "ok":
        return (
            "I wasn't able to pull specific attraction data for this destination, so the day plans "
            "above are more general -- worth checking a local guide or asking around once you're there "
            "for hidden gems."
        )
    return (
        "This itinerary is based on real search data for hotels, attractions, and weather -- but always "
        "worth double-checking prices closer to your travel date since they shift."
    )


def finalize_node(state: TripState) -> dict:
    final_itinerary = {
        "destination": state["destination"],
        "dates": f"{state['start_date']} to {state['end_date']}",
        "duration_days": state["duration_days"],
        "currency": state["currency"],
        "flight_summary": _format_flight_summary(state),
        "hotel_summary": _format_hotel_summary(state),
        "day_schedules": state["day_schedules"],
        "closing_notes": _closing_notes(state),
    }
    return {"final_itinerary": final_itinerary}
