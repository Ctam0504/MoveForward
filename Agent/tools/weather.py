import time
from typing import Any
import httpx

from src.config import get_settings
from src.schemas import WeatherHourItem

# In-memory TTL caches
_GEO_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_WEATHER_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}

_WMO_WEATHER_LABELS: dict[int, str] = {
    0: "Trời quang",
    1: "Nắng nhẹ",
    2: "Có mây rải rác",
    3: "Nhiều mây",
    45: "Sương mù",
    48: "Sương mù dày",
    51: "Mưa phùn nhẹ",
    53: "Mưa phùn vừa",
    55: "Mưa phùn dày",
    56: "Mưa phùn lạnh nhẹ",
    57: "Mưa phùn lạnh dày",
    61: "Mưa nhẹ",
    63: "Mưa vừa",
    65: "Mưa to",
    66: "Mưa lạnh nhẹ",
    67: "Mưa lạnh to",
    71: "Tuyết nhẹ",
    73: "Tuyết vừa",
    75: "Tuyết dày",
    77: "Hạt tuyết",
    80: "Mưa rào nhẹ",
    81: "Mưa rào vừa",
    82: "Mưa rào to",
    85: "Mưa tuyết nhẹ",
    86: "Mưa tuyết to",
    95: "Dông",
    96: "Dông kèm mưa đá nhẹ",
    99: "Dông kèm mưa đá mạnh",
}


def _wmo_to_label(code: int | None) -> str:
    if code is None:
        return "Không xác định"
    return _WMO_WEATHER_LABELS.get(code, f"Mã thời tiết {code}")


def _build_geocoding_candidates(location_hint: str) -> list[str]:
    """Generate progressive query candidates (e.g. 'Quận 1, TP.HCM' -> ['Quận 1, TP.HCM', 'TP.HCM', 'Ho Chi Minh'])."""
    raw = " ".join(location_hint.strip().split())
    if not raw:
        return []
    candidates = [raw]
    if "," in raw:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        for part in reversed(parts):
            if part not in candidates:
                candidates.append(part)
    expanded = []
    for c in candidates:
        expanded.append(c)
        lowered = c.lower()
        if lowered in {"tp.hcm", "tp hcm", "tphcm", "hcm", "sài gòn", "sai gon"}:
            expanded.append("Ho Chi Minh City")
        elif lowered in {"hn", "hà nội", "ha noi"}:
            expanded.append("Hanoi")
    # Deduplicate while preserving order
    seen: set[str] = set()
    return [x for x in expanded if not (x.lower() in seen or seen.add(x.lower()))]


async def _geocode_location(location_hint: str) -> dict[str, Any]:
    settings = get_settings()
    cache_key = " ".join(location_hint.strip().lower().split())
    now = time.monotonic()

    cached = _GEO_CACHE.get(cache_key)
    if cached and cached[0] > now:
        return cached[1]

    url = "https://geocoding-api.open-meteo.com/v1/search"
    candidates = _build_geocoding_candidates(location_hint)

    async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
        for query in candidates:
            resp = await client.get(
                url,
                params={"name": query, "count": 1, "language": "vi", "format": "json"},
            )
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results") or []
            if results:
                top = results[0]
                display_parts = [p for p in (top.get("name"), top.get("admin1"), top.get("country")) if p]
                result = {
                    "lat": float(top["latitude"]),
                    "lon": float(top["longitude"]),
                    "resolved_name": ", ".join(display_parts) if display_parts else query,
                    "timezone": top.get("timezone") or settings.default_timezone,
                }
                _GEO_CACHE[cache_key] = (now + settings.geocoding_cache_ttl_seconds, result)
                return result

    raise ValueError(f"Không tìm thấy tọa độ cho địa điểm '{location_hint}'.")


async def get_hourly_weather(
    date: str,
    location_hint: str | None = None,
    start_hour: int | None = None,
    end_hour: int | None = None,
) -> dict[str, Any]:
    """Fetch hourly weather forecast from Open-Meteo with dynamic geocoding and in-memory TTL cache."""
    settings = get_settings()
    hint = (location_hint or "").strip()
    if not hint:
        return {
            "date": date,
            "location": "",
            "hours": [],
            "error": "Thiếu 'location_hint' (tên thành phố/khu vực). Hãy truyền địa điểm cụ thể hoặc hỏi người dùng.",
        }

    try:
        geo = await _geocode_location(hint)
    except Exception as exc:
        return {
            "date": date,
            "location": hint,
            "hours": [],
            "error": f"Không thể định vị địa điểm '{hint}': {exc}",
        }

    cache_key = f"{geo['lat']:.3f},{geo['lon']:.3f}:{date}"
    now = time.monotonic()
    cached = _WEATHER_CACHE.get(cache_key)
    cache_hit = False

    if cached and cached[0] > now:
        hourly_rows = cached[1]
        cache_hit = True
    else:
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "apparent_temperature",
                    "precipitation_probability",
                    "precipitation",
                    "weather_code",
                    "wind_speed_10m",
                    "uv_index",
                    "is_day",
                ]
            ),
            "timezone": geo["timezone"],
            "start_date": date,
            "end_date": date,
        }
        try:
            async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            return {
                "date": date,
                "location": geo["resolved_name"],
                "hours": [],
                "error": f"Không thể lấy dự báo thời tiết từ Open-Meteo: {exc}",
            }

        hourly = payload.get("hourly") or {}
        times = hourly.get("time") or []
        temps = hourly.get("temperature_2m") or []
        feels = hourly.get("apparent_temperature") or []
        rain_probs = hourly.get("precipitation_probability") or []
        precips = hourly.get("precipitation") or []
        codes = hourly.get("weather_code") or []
        winds = hourly.get("wind_speed_10m") or []
        uvs = hourly.get("uv_index") or []
        is_days = hourly.get("is_day") or []

        hourly_rows = []
        for i, t in enumerate(times):
            code = int(codes[i]) if i < len(codes) and codes[i] is not None else None
            item = WeatherHourItem(
                time=t,
                temp_c=temps[i] if i < len(temps) else None,
                feels_like_c=feels[i] if i < len(feels) else None,
                rain_prob_pct=int(rain_probs[i]) if i < len(rain_probs) and rain_probs[i] is not None else None,
                precipitation_mm=precips[i] if i < len(precips) else None,
                weather_code=code,
                weather_label=_wmo_to_label(code),
                wind_speed_kmh=winds[i] if i < len(winds) else None,
                uv_index=uvs[i] if i < len(uvs) else None,
                is_day=bool(is_days[i]) if i < len(is_days) and is_days[i] is not None else True,
            )
            hourly_rows.append(item.model_dump())

        _WEATHER_CACHE[cache_key] = (now + settings.weather_cache_ttl_seconds, hourly_rows)

    filtered_rows = []
    for row in hourly_rows:
        try:
            hour = int(row["time"][11:13])
        except (ValueError, IndexError):
            continue
        if start_hour is not None and hour < start_hour:
            continue
        if end_hour is not None and hour > end_hour:
            continue
        filtered_rows.append(row)

    return {
        "date": date,
        "location": geo["resolved_name"],
        "latitude": geo["lat"],
        "longitude": geo["lon"],
        "cache_hit": cache_hit,
        "count": len(filtered_rows),
        "hours": filtered_rows,
    }
