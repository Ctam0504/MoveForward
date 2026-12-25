from datetime import datetime
from typing import Any
import httpx

from src.config import get_settings
from src.schemas import EventItem


def _parse_iso_datetime(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _normalize_event(raw: dict[str, Any] | EventItem) -> EventItem:
    if isinstance(raw, EventItem):
        return raw
    return EventItem(
        id=str(raw["id"]) if raw.get("id") is not None else None,
        title=str(raw.get("title", "")),
        start_time=str(raw.get("start_time") or raw.get("startTime") or ""),
        end_time=str(raw.get("end_time") or raw.get("endTime") or ""),
        location=str(raw.get("location") or ""),
        is_outdoor=bool(
            raw.get("is_outdoor")
            if "is_outdoor" in raw
            else raw.get("isOutdoor", False)
        ),
    )


def _filter_events(
    events: list[EventItem],
    date: str,
    start_hour: int | None = None,
    end_hour: int | None = None,
) -> list[EventItem]:
    filtered: list[EventItem] = []
    for ev in events:
        if not ev.start_time.startswith(date):
            continue
        if start_hour is not None or end_hour is not None:
            dt_start = _parse_iso_datetime(ev.start_time)
            dt_end = _parse_iso_datetime(ev.end_time)
            if dt_start is not None:
                ev_start_h = dt_start.hour
                ev_end_h = dt_end.hour if dt_end is not None else ev_start_h
                if start_hour is not None and ev_end_h < start_hour:
                    continue
                if end_hour is not None and ev_start_h > end_hour:
                    continue
        filtered.append(ev)
    filtered.sort(key=lambda e: e.start_time)
    return filtered


async def get_timetable(
    date: str,
    start_hour: int | None = None,
    end_hour: int | None = None,
    *,
    timetable_context: list[EventItem] | None = None,
    auth_token: str | None = None,
    known_events: dict[str, EventItem] | None = None,
) -> dict[str, Any]:
    """Read-only tool to fetch user's timetable events for a given date."""
    settings = get_settings()
    source = "backend"
    raw_events: list[EventItem] = []

    if timetable_context is not None:
        source = "request_context"
        raw_events = [_normalize_event(ev) for ev in timetable_context]
    else:
        url = f"{settings.backend_base_url.rstrip('/')}{settings.backend_timetable_path}"
        headers: dict[str, str] = {}
        if auth_token:
            headers["Authorization"] = (
                auth_token
                if auth_token.lower().startswith("bearer ")
                else f"Bearer {auth_token}"
            )
        try:
            async with httpx.AsyncClient(timeout=settings.backend_timeout_seconds) as client:
                resp = await client.get(url, params={"date": date}, headers=headers)
                resp.raise_for_status()
                payload = resp.json()
                items = payload.get("data", payload) if isinstance(payload, dict) else payload
                if isinstance(items, list):
                    raw_events = [_normalize_event(item) for item in items]
        except Exception as exc:
            return {
                "date": date,
                "source": "backend_error",
                "events": [],
                "count": 0,
                "error": f"Không thể đọc thời gian biểu từ BackEnd: {exc}",
            }

    events = _filter_events(raw_events, date=date, start_hour=start_hour, end_hour=end_hour)
    if known_events is not None:
        for ev in events:
            if ev.id:
                known_events[ev.id] = ev

    return {
        "date": date,
        "start_hour": start_hour,
        "end_hour": end_hour,
        "source": source,
        "count": len(events),
        "events": [ev.model_dump() for ev in events],
    }
