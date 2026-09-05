"""
SerpApi client wrapper.
"""

import os
import time
import requests

SERPAPI_BASE = "https://serpapi.com/search"


def _get_with_retry(url: str, params: dict, timeout: int, max_retries: int = 3) -> requests.Response:
    """Retry with backoff -- our fan-out fires flights/hotels/attractions at
    SerpApi simultaneously, which can trip transient rate-limiting."""
    last_exc = None
    for attempt in range(max_retries):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code == 429:
                raise requests.HTTPError(f"429 rate limited (attempt {attempt + 1})")
            resp.raise_for_status()
            return resp
        except (requests.HTTPError, requests.ConnectionError, requests.Timeout) as e:
            last_exc = e
            if attempt < max_retries - 1:
                time.sleep(0.5 * (2 ** attempt))
    raise last_exc


def get_airport_code(city: str) -> str | None:
    params = {
        "engine": "google_flights_autocomplete",
        "q": city,
        "exclude_regions": "true",
        "api_key": os.environ["SERPAPI_KEY"],
    }
    resp = _get_with_retry(SERPAPI_BASE, params, timeout=10)
    data = resp.json()
    suggestions = data.get("suggestions") or []
    for suggestion in suggestions:
        airports = suggestion.get("airports") or []
        if airports:
            return airports[0]["id"]
    return None


BUDGET_TO_HOTEL_FILTER = {
    "budget": {"max_price": 3000},
    "mid": {"min_price": 3000, "max_price": 8000},
    "luxury": {"min_price": 8000},
}

HOTEL_BUDGET_SHARE = 0.5
FLIGHT_BUDGET_SHARE = 0.4


def search_hotels(destination: str, check_in: str, check_out: str, adults: int,
                   currency: str, budget_level: str, budget_amount: int | None = None,
                   duration_days: int | None = None) -> dict:
    params = {
        "engine": "google_hotels",
        "q": destination,
        "check_in_date": check_in,
        "check_out_date": check_out,
        "adults": adults or 1,
        "currency": currency,
        "api_key": os.environ["SERPAPI_KEY"],
    }
    if budget_amount and duration_days:
        per_night_cap = max(int((budget_amount * HOTEL_BUDGET_SHARE) / duration_days), 1)
        params["max_price"] = per_night_cap
    else:
        params.update(BUDGET_TO_HOTEL_FILTER.get(budget_level, {}))

    resp = _get_with_retry(SERPAPI_BASE, params, timeout=15)
    return resp.json()


def search_attractions(destination: str, limit: int = 30) -> list[dict]:
    params = {
        "engine": "tripadvisor",
        "q": destination,
        "search_filter": "A",
        "tripadvisor_domain": "www.tripadvisor.com",
        "limit": limit,
        "api_key": os.environ["SERPAPI_KEY"],
    }
    resp = _get_with_retry(SERPAPI_BASE, params, timeout=15)
    data = resp.json()
    places = data.get("places") or []
    return [p for p in places if p.get("place_type") == "ATTRACTION"]


def search_flights(origin_code: str, dest_code: str, outbound_date: str,
                    return_date: str, currency: str) -> dict:
    params = {
        "engine": "google_flights",
        "departure_id": origin_code,
        "arrival_id": dest_code,
        "outbound_date": outbound_date,
        "return_date": return_date,
        "currency": currency,
        "type": "1",
        "api_key": os.environ["SERPAPI_KEY"],
    }
    resp = _get_with_retry(SERPAPI_BASE, params, timeout=15)
    return resp.json()