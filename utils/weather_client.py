import requests
from datetime import date, datetime, timedelta

FORECAST_BASE = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_BASE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_HORIZON_DAYS = 14


def _days_until(start_date: str) -> int:
    return (datetime.strptime(start_date, "%Y-%m-%d").date() - date.today()).days


def get_weather_plan(lat: float, lon: float, start_date: str, end_date: str) -> list[dict]:
    if _days_until(start_date) <= FORECAST_HORIZON_DAYS:
        return _fetch_real_forecast(lat, lon, start_date, end_date)
    return _fetch_climate_normal(lat, lon, start_date, end_date)


def _fetch_real_forecast(lat, lon, start_date, end_date):
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": start_date, "end_date": end_date,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
    }
    resp = requests.get(FORECAST_BASE, params=params, timeout=10)
    resp.raise_for_status()
    daily = resp.json()["daily"]
    return [
        {
            "date": daily["time"][i],
            "condition": _weather_code_to_condition(daily["weather_code"][i]),
            "temp_high": round(daily["temperature_2m_max"][i]),
            "temp_low": round(daily["temperature_2m_min"][i]),
            "precipitation_chance": daily["precipitation_probability_max"][i],
            "is_forecast": True,
        }
        for i in range(len(daily["time"]))
    ]


def _fetch_climate_normal(lat, lon, start_date, end_date):
    last_year = str(int(start_date[:4]) - 1)
    hist_start = last_year + start_date[4:]
    hist_end = last_year + end_date[4:]
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": hist_start, "end_date": hist_end,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
    }
    resp = requests.get(ARCHIVE_BASE, params=params, timeout=10)
    resp.raise_for_status()
    daily = resp.json()["daily"]
    real_dates = _date_range(start_date, end_date)
    return [
        {
            "date": real_dates[i] if i < len(real_dates) else daily["time"][i],
            "condition": _weather_code_to_condition(daily["weather_code"][i]),
            "temp_high": round(daily["temperature_2m_max"][i]),
            "temp_low": round(daily["temperature_2m_min"][i]),
            "precipitation_chance": daily["precipitation_probability_max"][i],
            "is_forecast": False,
        }
        for i in range(len(daily["time"]))
    ]


def _date_range(start_date, end_date):
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    days, current = [], start
    while current <= end:
        days.append(current.isoformat())
        current += timedelta(days=1)
    return days


def _weather_code_to_condition(code: int) -> str:
    if code == 0: return "sunny"
    if code in (1, 2, 3): return "cloudy"
    if code in (45, 48): return "foggy"
    if code in range(51, 68): return "rainy"
    if code in range(71, 78): return "snowy"
    if code in range(80, 100): return "stormy"
    return "unknown"