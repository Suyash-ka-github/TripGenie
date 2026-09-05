import requests

GEOCODING_BASE = "https://geocoding-api.open-meteo.com/v1/search"


def geocode(destination: str) -> tuple[float, float] | None:
    params = {"name": destination, "count": 1}
    resp = requests.get(GEOCODING_BASE, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    results = data.get("results") or []
    if not results:
        return None

    first = results[0]
    return first["latitude"], first["longitude"]