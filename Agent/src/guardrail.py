import re

_TIMETABLE_PATTERN = re.compile(
    r"(lịch|hẹn|sự kiện|thời gian biểu|hôm nay|ngày mai|chiều nay|tối nay|sáng nay|"
    r"mấy giờ|\b\d{1,2}\s*(?:h|giờ)\b|đổi lịch|thêm lịch|xóa lịch|tạo lịch|dời lịch|hủy)",
    re.IGNORECASE,
)

_WEATHER_PATTERN = re.compile(
    r"(thời tiết|mưa|nắng|nhiệt độ|gió|tia uv|nóng|lạnh|bão|dông|âm u)",
    re.IGNORECASE,
)

_PLACES_PATTERN = re.compile(
    r"(địa điểm|ở đâu|chỗ nào|quán|phòng gym|công viên|nhà hàng|sân|trung tâm|tìm chỗ|gợi ý chỗ)",
    re.IGNORECASE,
)

_HALLUCINATION_MARKERS = (
    "```json",
    '"events"',
    '"start_time"',
    '"end_time"',
    "đang tra cứu",
    "đang kiểm tra lịch",
)


def required_read_tools(user_message: str) -> list[str]:
    """Return read tools required to ground the answer for this user query."""
    required: list[str] = []
    if _TIMETABLE_PATTERN.search(user_message):
        required.append("get_timetable")
    if _WEATHER_PATTERN.search(user_message):
        required.append("get_hourly_weather")
    if _PLACES_PATTERN.search(user_message):
        required.append("search_places")
    return required


def missing_required_tools(user_message: str, executed_tools: set[str]) -> list[str]:
    return [tool for tool in required_read_tools(user_message) if tool not in executed_tools]


def is_hallucinated_response(reply_text: str, executed_tools: set[str]) -> bool:
    if executed_tools:
        return False
    lowered = reply_text.lower()
    return any(marker in lowered for marker in _HALLUCINATION_MARKERS)


def build_guardrail_correction(missing_tools: list[str], date_hint: str | None) -> str:
    tools_str = ", ".join(missing_tools)
    date_note = f" với date='{date_hint}'" if date_hint else ""
    return (
        f"[GUARDRAIL] Bạn CHƯA gọi tool bắt buộc ({tools_str}). "
        f"Tuyệt đối không tự bịa sự kiện, thời tiết hay viết JSON giả. "
        f"Hãy gọi ngay tool {tools_str}{date_note} qua function calling."
    )


def ungrounded_fallback_message(missing_tools: list[str]) -> str:
    tools_str = ", ".join(missing_tools)
    return (
        f"[Guardrail] Không thể trả lời vì model chưa gọi công cụ tra cứu dữ liệu thật ({tools_str}). "
        "Vui lòng thử hỏi lại rõ hơn hoặc kiểm tra cấu hình tool-calling của model Ollama."
    )
