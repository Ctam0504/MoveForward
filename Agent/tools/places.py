from typing import Any
from urllib.parse import quote_plus
import httpx

from src.config import get_settings
from src.schemas import PlaceItem


_PRICE_LEVEL_MAP: dict[str, str] = {
    "PRICE_LEVEL_FREE": "Miễn phí",
    "PRICE_LEVEL_INEXPENSIVE": "Bình dân ($)",
    "PRICE_LEVEL_MODERATE": "Trung bình ($$)",
    "PRICE_LEVEL_EXPENSIVE": "Cao cấp ($$$)",
    "PRICE_LEVEL_VERY_EXPENSIVE": "Rất cao cấp ($$$$)",
}


def _build_fallback_result(query: str, location_hint: str | None = None, reason: str = "") -> dict[str, Any]:
    full_query = f"{query} {location_hint}".strip() if location_hint else query.strip()
    maps_url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(full_query)}"
    fallback_item = PlaceItem(
        name=f"Tìm kiếm Google Maps: {full_query}",
        address=location_hint or "",
        maps_url=maps_url,
        primary_type="search_link",
        source="fallback",
    )
    return {
        "query": full_query,
        "source": "fallback",
        "fallback_reason": reason or "Sử dụng liên kết tìm kiếm Google Maps.",
        "count": 1,
        "places": [fallback_item.model_dump()],
    }


async def search_places(
    query: str,
    location_hint: str | None = None,
    max_results: int = 5,
) -> dict[str, Any]:
    """Search 3-5 places via Google Places API (New v1), falling back to Google Maps link."""
    settings = get_settings()
    limit = max(3, min(max_results, settings.places_max_results, 5))
    search_query = f"{query} {location_hint}".strip() if location_hint else query.strip()

    if not settings.google_places_api_key:
        return _build_fallback_result(
            query=query,
            location_hint=location_hint,
            reason="Chưa cấu hình GOOGLE_PLACES_API_KEY.",
        )

    url = "https://places.googleapis.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.google_places_api_key,
        "X-Goog-FieldMask": ",".join(
            [
                "places.displayName",
                "places.formattedAddress",
                "places.rating",
                "places.userRatingCount",
                "places.currentOpeningHours.openNow",
                "places.currentOpeningHours.weekdayDescriptions",
                "places.priceLevel",
                "places.primaryType",
                "places.googleMapsUri",
            ]
        ),
    }
    body = {
        "textQuery": search_query,
        "languageCode": settings.places_language_code,
        "regionCode": settings.places_region_code,
        "maxResultCount": limit,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        return _build_fallback_result(
            query=query,
            location_hint=location_hint,
            reason=f"Google Places API lỗi hoặc hết quota: {exc}",
        )

    raw_places = data.get("places") or []
    if not raw_places:
        return _build_fallback_result(
            query=query,
            location_hint=location_hint,
            reason="Không tìm thấy kết quả trực tiếp từ Google Places.",
        )

    places: list[dict[str, Any]] = []
    for p in raw_places[:limit]:
        display_name = (p.get("displayName") or {}).get("text") or "Địa điểm"
        opening = p.get("currentOpeningHours") or {}
        price_raw = p.get("priceLevel")
        item = PlaceItem(
            name=display_name,
            address=p.get("formattedAddress") or "",
            rating=p.get("rating"),
            user_rating_count=p.get("userRatingCount"),
            open_now=opening.get("openNow"),
            opening_hours=opening.get("weekdayDescriptions") or [],
            price_level=_PRICE_LEVEL_MAP.get(price_raw, price_raw) if price_raw else None,
            primary_type=p.get("primaryType") or "",
            maps_url=p.get("googleMapsUri")
            or f"https://www.google.com/maps/search/?api=1&query={quote_plus(display_name)}",
            source="google_places",
        )
        places.append(item.model_dump())

    return {
        "query": search_query,
        "source": "google_places",
        "count": len(places),
        "places": places,
    }
