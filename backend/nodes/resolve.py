from backend.state import TripState
from backend.utils.serpapi_client import get_airport_code
from backend.utils.geocoding import geocode
from backend.utils.llm import call_llm, parse_json_response


AIRPORT_FALLBACK_PROMPT = """What is the primary IATA airport code for {city}?
Respond with JSON only: {{"iata_code": "XXX"}} using the 3-letter code, or
{{"iata_code": null}} if you are not confident.
"""


def _llm_airport_fallback(city: str) -> str | None:
    prompt = AIRPORT_FALLBACK_PROMPT.format(city=city)
    raw = call_llm(prompt, provider="groq", json_mode=True, temperature=0.0)
    parsed = parse_json_response(raw)
    code = parsed.get("iata_code")
    return code if code and len(code) == 3 else None


def resolve_node(state: TripState) -> TripState:
    if state.get("origin_city") and not state.get("origin_airport_code"):
        try:
            code = get_airport_code(state["origin_city"])
        except Exception:
            code = None
        if not code:
            code = _llm_airport_fallback(state["origin_city"])
        state["origin_airport_code"] = code

    if state.get("destination") and not state.get("destination_airport_code"):
        try:
            code = get_airport_code(state["destination"])
        except Exception:
            code = None
        if not code:
            code = _llm_airport_fallback(state["destination"])
        state["destination_airport_code"] = code

    if state.get("destination") and state.get("destination_lat") is None:
        try:
            coords = geocode(state["destination"])
        except Exception:
            coords = None
        if coords:
            state["destination_lat"], state["destination_lon"] = coords

    return state
