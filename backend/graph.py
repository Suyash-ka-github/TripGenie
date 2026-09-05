"""The compiled TripGenie LangGraph workflow.

Keeping graph construction in this import-safe module lets the CLI and web API
use the same checkpointer and interrupt behaviour.
"""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from backend.nodes.finalize import finalize_node
from backend.nodes.itinerary import plan_itinerary_node
from backend.nodes.parse import parse_node
from backend.nodes.resolve import resolve_node
from backend.nodes.search_dispatch import (
    build_availability_notes,
    search_attractions_node,
    search_flights_node,
    search_hotels_node,
    search_weather_node,
)
from backend.nodes.validate import (
    check_date_range_node,
    check_dates_node,
    check_destination_node,
)
from backend.state import TripState


builder = StateGraph(TripState)

builder.add_node("parse", parse_node)
builder.add_node("check_destination", check_destination_node)
builder.add_node("check_dates", check_dates_node)
builder.add_node("check_date_range", check_date_range_node)
builder.add_node("resolve", resolve_node)
builder.add_node("search_flights", search_flights_node)
builder.add_node("search_hotels", search_hotels_node)
builder.add_node("search_attractions", search_attractions_node)
builder.add_node("search_weather", search_weather_node)
builder.add_node("build_notes", build_availability_notes)
builder.add_node("plan_itinerary", plan_itinerary_node)
builder.add_node("finalize", finalize_node)

builder.set_entry_point("parse")
builder.add_edge("parse", "check_destination")
builder.add_edge("check_destination", "check_dates")
builder.add_edge("check_dates", "check_date_range")
builder.add_edge("check_date_range", "resolve")

builder.add_edge("resolve", "search_flights")
builder.add_edge("resolve", "search_hotels")
builder.add_edge("resolve", "search_attractions")
builder.add_edge("resolve", "search_weather")

builder.add_edge("search_flights", "build_notes")
builder.add_edge("search_hotels", "build_notes")
builder.add_edge("search_attractions", "build_notes")
builder.add_edge("search_weather", "build_notes")

builder.add_edge("build_notes", "plan_itinerary")
builder.add_edge("plan_itinerary", "finalize")
builder.add_edge("finalize", END)

# A single in-memory checkpointer retains a paused state for each thread_id
# until this Python process is restarted.
graph = builder.compile(checkpointer=MemorySaver())
