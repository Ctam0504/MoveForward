from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator


class EventItem(BaseModel):
    id: str | None = None
    title: str
    start_time: str = Field(description="ISO-8601 datetime, e.g. 2026-12-26T17:00:00")
    end_time: str = Field(description="ISO-8601 datetime, e.g. 2026-12-26T18:00:00")
    location: str = ""
    is_outdoor: bool = False


class ProposedAction(BaseModel):
    action_id: str
    action_type: Literal["CREATE", "UPDATE", "DELETE"]
    target_event_id: str | None = None
    before: EventItem | None = None
    after: EventItem | None = None

    @model_validator(mode="after")
    def validate_action_contract(self) -> "ProposedAction":
        if self.action_type == "CREATE":
            self.target_event_id = None
            self.before = None
            if self.after is None:
                raise ValueError("CREATE action requires 'after' event data.")
        elif self.action_type == "UPDATE":
            if not self.target_event_id:
                raise ValueError("UPDATE action requires 'target_event_id'.")
            if self.after is None:
                raise ValueError("UPDATE action requires 'after' event data.")
        elif self.action_type == "DELETE":
            if not self.target_event_id:
                raise ValueError("DELETE action requires 'target_event_id'.")
            self.after = None
        return self


class ToolTrace(BaseModel):
    step: int
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result_summary: Any = None
    duration_ms: float = 0.0
    error: str | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User natural language request")
    date: str | None = Field(
        default=None,
        description="Optional active date context (YYYY-MM-DD)",
    )
    location_hint: str | None = Field(
        default=None,
        description="Optional user location hint (e.g. 'Quận 1, TP.HCM')",
    )
    history: list[ChatMessage] = Field(
        default_factory=list,
        description="Optional recent conversation turns for context",
    )
    auth_token: str | None = Field(
        default=None,
        description="Optional Bearer token forwarded to BackEnd for read-only timetable access",
    )
    timetable_context: list[EventItem] | None = Field(
        default=None,
        description="Optional pre-fetched events snapshot from BackEnd/FrontEnd",
    )


class ChatResponse(BaseModel):
    reply: str
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    tool_traces: list[ToolTrace] = Field(default_factory=list)


class WeatherHourItem(BaseModel):
    time: str
    temp_c: float | None = None
    feels_like_c: float | None = None
    rain_prob_pct: int | None = None
    precipitation_mm: float | None = None
    weather_code: int | None = None
    weather_label: str
    wind_speed_kmh: float | None = None
    uv_index: float | None = None
    is_day: bool = True


class PlaceItem(BaseModel):
    name: str
    address: str = ""
    rating: float | None = None
    user_rating_count: int | None = None
    open_now: bool | None = None
    opening_hours: list[str] = Field(default_factory=list)
    price_level: str | None = None
    primary_type: str = ""
    maps_url: str
    source: Literal["google_places", "fallback"]
