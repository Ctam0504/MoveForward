from typing import Any

from src.prompt import get_today_date
from src.schemas import ChatRequest
from tools.places import search_places
from tools.propose import ProposalCollector
from tools.show import get_timetable
from tools.weather import get_hourly_weather

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_timetable",
            "description": "Đọc danh sách sự kiện trong thời gian biểu theo ngày.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Ngày cần xem theo định dạng YYYY-MM-DD.",
                    },
                    "start_hour": {
                        "type": "integer",
                        "description": "Giờ bắt đầu lọc (0-23), tùy chọn.",
                    },
                    "end_hour": {
                        "type": "integer",
                        "description": "Giờ kết thúc lọc (0-23), tùy chọn.",
                    },
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_hourly_weather",
            "description": "Tra cứu dự báo thời tiết theo giờ (Open-Meteo) cho một ngày và khu vực.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Ngày cần xem thời tiết (YYYY-MM-DD).",
                    },
                    "location_hint": {
                        "type": "string",
                        "description": "Tên thành phố hoặc khu vực cụ thể, ví dụ 'Hà Nội', 'Đà Nẵng', 'Quận 1, TP.HCM'.",
                    },
                    "start_hour": {
                        "type": "integer",
                        "description": "Giờ bắt đầu lọc (0-23), tùy chọn.",
                    },
                    "end_hour": {
                        "type": "integer",
                        "description": "Giờ kết thúc lọc (0-23), tùy chọn.",
                    },
                },
                "required": ["date", "location_hint"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_places",
            "description": "Tìm 3-5 địa điểm phù hợp để so sánh và gợi ý cho người dùng.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Loại địa điểm cần tìm, ví dụ 'phòng gym', 'quán cà phê'.",
                    },
                    "location_hint": {
                        "type": "string",
                        "description": "Khu vực tìm kiếm.",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Số lượng kết quả (3 đến 5).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_create_event",
            "description": "Đề xuất tạo sự kiện mới (chờ người dùng xác nhận).",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "start_time": {"type": "string", "description": "ISO-8601 datetime"},
                    "end_time": {"type": "string", "description": "ISO-8601 datetime"},
                    "location": {"type": "string"},
                    "is_outdoor": {"type": "boolean"},
                },
                "required": ["title", "start_time", "end_time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_update_event",
            "description": "Đề xuất sửa sự kiện đã có (chờ người dùng xác nhận).",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_event_id": {"type": "string"},
                    "title": {"type": "string"},
                    "start_time": {"type": "string", "description": "ISO-8601 datetime"},
                    "end_time": {"type": "string", "description": "ISO-8601 datetime"},
                    "location": {"type": "string"},
                    "is_outdoor": {"type": "boolean"},
                },
                "required": ["target_event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_delete_event",
            "description": "Đề xuất xóa sự kiện đã có (chờ người dùng xác nhận).",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_event_id": {"type": "string"},
                },
                "required": ["target_event_id"],
            },
        },
    },
]

# Dynamic per-tool usage guidance injected only after the agent selects that tool.
TOOL_STRATEGIES: dict[str, str] = {
    "get_timetable": (
        "Chiến lược: Dùng đúng 'id' của sự kiện làm 'target_event_id' nếu cần gọi "
        "propose_update_event hoặc propose_delete_event. Nếu có sự kiện is_outdoor=true, "
        "cân nhắc kiểm tra thời tiết bằng get_hourly_weather theo địa điểm của sự kiện."
    ),
    "get_hourly_weather": (
        "Chiến lược: Trích dẫn số liệu thực tế (nhiệt độ, xác suất mưa, lượng mưa, UV, gió) "
        "trong câu trả lời. Nếu thời tiết xấu ảnh hưởng hoạt động ngoài trời, có thể gọi "
        "search_places tìm địa điểm trong nhà thay thế hoặc đề xuất đổi giờ."
    ),
    "search_places": (
        "Chiến lược: Chọn 1 địa điểm phù hợp nhất làm gợi ý chính để đưa vào propose_*, "
        "và liệt kê ngắn gọn các phương án thay thế kèm link Google Maps (maps_url) trong reply."
    ),
    "propose_create_event": (
        "Chiến lược: Đề xuất đã được ghi vào proposed_actions. Hãy giải thích rõ và nhắc "
        "người dùng tích Xác nhận hoặc Không xác nhận trên giao diện."
    ),
    "propose_update_event": (
        "Chiến lược: Đề xuất cập nhật đã được ghi vào proposed_actions. Hãy giải thích lý do "
        "thay đổi và nhắc người dùng tích Xác nhận hoặc Không xác nhận."
    ),
    "propose_delete_event": (
        "Chiến lược: Đề xuất xóa đã được ghi vào proposed_actions. Hãy nêu rõ sự kiện dự kiến "
        "xóa và nhắc người dùng tích Xác nhận hoặc Không xác nhận."
    ),
}


def summarize_tool_result(tool_name: str, result: dict[str, Any]) -> Any:
    if result.get("error"):
        return {"error": result["error"]}
    if tool_name == "get_timetable":
        return {"date": result.get("date"), "count": result.get("count", 0), "source": result.get("source")}
    if tool_name == "get_hourly_weather":
        return {
            "date": result.get("date"),
            "location": result.get("location"),
            "count": result.get("count", 0),
            "cache_hit": result.get("cache_hit", False),
        }
    if tool_name == "search_places":
        return {
            "query": result.get("query"),
            "source": result.get("source"),
            "count": result.get("count", 0),
        }
    return {"status": result.get("status"), "action_id": (result.get("action") or {}).get("action_id")}


async def dispatch_tool(
    tool_name: str,
    arguments: dict[str, Any],
    request: ChatRequest,
    collector: ProposalCollector,
) -> dict[str, Any]:
    if tool_name == "get_timetable":
        result = await get_timetable(
            date=arguments.get("date") or request.date or get_today_date(),
            start_hour=arguments.get("start_hour"),
            end_hour=arguments.get("end_hour"),
            timetable_context=request.timetable_context,
            auth_token=request.auth_token,
            known_events=collector.known_events,
        )
    elif tool_name == "get_hourly_weather":
        result = await get_hourly_weather(
            date=arguments.get("date") or request.date or get_today_date(),
            location_hint=arguments.get("location_hint") or request.location_hint,
            start_hour=arguments.get("start_hour"),
            end_hour=arguments.get("end_hour"),
        )
    elif tool_name == "search_places":
        result = await search_places(
            query=arguments.get("query", ""),
            location_hint=arguments.get("location_hint") or request.location_hint,
            max_results=int(arguments.get("max_results", 5)),
        )
    elif tool_name == "propose_create_event":
        result = collector.propose_create_event(
            title=arguments.get("title", ""),
            start_time=arguments.get("start_time", ""),
            end_time=arguments.get("end_time", ""),
            location=arguments.get("location", ""),
            is_outdoor=bool(arguments.get("is_outdoor", False)),
        )
    elif tool_name == "propose_update_event":
        result = collector.propose_update_event(
            target_event_id=str(arguments.get("target_event_id", "")),
            title=arguments.get("title"),
            start_time=arguments.get("start_time"),
            end_time=arguments.get("end_time"),
            location=arguments.get("location"),
            is_outdoor=arguments.get("is_outdoor"),
        )
    elif tool_name == "propose_delete_event":
        result = collector.propose_delete_event(
            target_event_id=str(arguments.get("target_event_id", "")),
        )
    else:
        return {"error": f"Tool '{tool_name}' không được hỗ trợ."}

    if tool_name in TOOL_STRATEGIES and not result.get("error"):
        result["_strategy"] = TOOL_STRATEGIES[tool_name]
    return result
