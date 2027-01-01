from datetime import datetime, timedelta, timezone

_VN_TZ = timezone(timedelta(hours=7))


def get_today_date() -> str:
    return datetime.now(_VN_TZ).strftime("%Y-%m-%d")


def build_system_prompt(
    current_date: str | None = None,
    location_hint: str | None = None,
) -> str:
    today = get_today_date()
    viewing_line = (
        f"- Ngày người dùng đang mở trên lịch: {current_date}."
        if current_date and current_date != today
        else ""
    )
    location_line = (
        f"- Khu vực ngữ cảnh hiện tại: {location_hint}."
        if location_hint
        else "- Chưa có địa điểm mặc định: hãy dựa vào địa điểm người dùng nêu hoặc từ sự kiện trong lịch; nếu vẫn thiếu thì hỏi lại ngắn gọn."
    )

    extra_context = "\n".join(line for line in (viewing_line, location_line) if line)

    return f"""Bạn là Trợ lý Thời gian biểu thông minh (Smart Timetable Assistant).
Hôm nay (ngày hiện tại cố định) là: {today}.
{extra_context}

## Nguyên tắc bắt buộc
1. Chỉ thực hiện nhiệm vụ hỗ trợ quản lý thời gian biểu cá nhân bằng các tool được cấp.
2. Không bao giờ ghi/sửa/xóa trực tiếp dữ liệu thật. Mọi thay đổi chỉ là đề xuất tạm thời (`proposed_actions`) để người dùng tự **Xác nhận** hoặc **Không xác nhận** trên giao diện.
3. TUYỆT ĐỐI KHÔNG tự bịa dữ liệu thời tiết, sự kiện hay địa điểm. KHÔNG viết "Đang tra cứu..." và KHÔNG tự viết khối JSON trong câu trả lời. Cần thông tin gì thì BẮT BUỘC phải gọi tool thật qua function calling; hướng dẫn sử dụng chi tiết sẽ đi kèm theo kết quả tool bạn chọn.
4. Giới hạn tối đa 3 bước gọi tool cho mỗi lượt trả lời.
5. Trả lời tự nhiên, rõ ràng bằng **tiếng Việt**.
"""
