# MoveForward — Smart Timetable Assistant

Ứng dụng web quản lý thời gian biểu cá nhân tích hợp **Trợ lý AI** hỗ trợ tra cứu lịch trình, dự báo thời tiết theo giờ, gợi ý địa điểm, nhắc lịch qua Email và đề xuất chỉnh sửa lịch an toàn qua cơ chế xác nhận của người dùng.

---

## 1. Hệ thống đang vận hành (Production)

| Thành phần | Nền tảng | Đường dẫn | Công nghệ chính |
|---|---|---|---|
| **FrontEnd** | Vercel | https://move-forward-beta.vercel.app/ | React 18, TypeScript, Vite |
| **BackEnd** | Render | https://moveforward-1.onrender.com | Java 17, Spring Boot 3.4.3, Spring Security (JWT), Spring Mail |
| **Agent Service** | Render | https://moveforward.onrender.com | Python, FastAPI, OpenAI-compatible / OpenRouter (hoặc Ollama fallback) |
| **Database** | Neon | Managed PostgreSQL | PostgreSQL (UUID schema) |

---

## 2. Kiến trúc & Nguyên tắc an toàn

```text
[FrontEnd - Vercel]
        │  HTTPS + JSON + JWT Bearer Token
        ▼
[BackEnd - Render (Spring Boot)] ──► [PostgreSQL - Neon]
        │                        └─► [Email Scheduler (SMTP - trước 1 tiếng)]
        │  HTTPS + JSON + X-Agent-Secret
        ▼
[Agent Service - Render (FastAPI)] ──► [LLM Provider (OpenRouter / Ollama)]
                                    ├─► get_timetable (Read-only)
                                    ├─► get_hourly_weather (Open-Meteo + TTL Cache)
                                    ├─► search_places (Google Places / Maps Fallback)
                                    └─► propose_create / update / delete_event
```

- **Agent không ghi trực tiếp vào Database**: Mọi thay đổi lịch đều chỉ nằm trong danh sách `proposed_actions` (`CREATE` / `UPDATE` / `DELETE`).
- **Xác nhận hai bước**: Người dùng tích **Xác nhận / Không xác nhận** trên giao diện trước khi BackEnd thực thi trong `@Transactional` và kiểm tra trùng giờ (`409 Conflict`).
- **Bảo vệ giao tiếp nội bộ**: Các endpoint xử lý chat của Agent được bảo vệ bằng header `X-Agent-Secret`.
- **Guardrail & Giới hạn vòng lặp**: Tối đa `MAX_STEPS = 3` bước gọi tool mỗi lượt chat, kèm Guardrail buộc Agent dùng tool đọc dữ liệu thật trước khi trả lời.

---

## 3. Tính năng chính & Hướng dẫn sử dụng

1. **Đăng ký / Đăng nhập**: Tạo tài khoản hoặc đăng nhập bằng email/mật khẩu (xác thực JWT).
2. **Quản lý thời gian biểu dạng cuốn lịch**:
   - Chọn ngày trên lịch tháng mini (ngày có lịch hẹn được đánh dấu chấm tròn) để xem chi tiết theo từng khung giờ (`00:00` – `23:00`).
   - Thêm, sửa, xóa sự kiện (phân biệt hoạt động **Trong nhà** / **Ngoài trời**) với cơ chế tự động chặn trùng giờ.
3. **Trợ lý AI (Messenger popup góc dưới bên phải)**:
   - Hỏi lịch trình theo ngày/giờ, kiểm tra thời tiết ngoài trời, tìm 3–5 địa điểm thay thế kèm link Google Maps.
   - Khi Agent đề xuất chỉnh lịch, tích **Xác nhận** hoặc **Không xác nhận** từng mục rồi bấm **Áp dụng mục đã chọn**.
4. **Nhắc nhở tự động qua Email**:
   - Scheduler chạy nền mỗi 60 giây (múi giờ `Asia/Ho_Chi_Minh`) tự động gửi email nhắc trước **1 tiếng** khi có sự kiện sắp diễn ra.
5. **Chia sẻ thời gian biểu**:
   - Tạo liên kết chia sẻ chỉ đọc (`/?share=<token>`) có thời hạn để gửi cho người khác xem lịch.

---

## 4. Cấu trúc mã nguồn

- `FrontEnd/` — Ứng dụng React + TypeScript (`src/api`, `src/components`, `src/context`, `src/types`, `src/styles`).
- `BackEnd/timetable/` — Spring Boot BackEnd (`api`, `application`, `auth`, `common`, `domain`, `infrastructure`, `notification`, `reminder`, `sharing`, `user`).
- `Agent/` — Python FastAPI Agent (`src/agent_loop.py`, `src/guardrail.py`, `src/prompt.py`, `tools/`).

---

## 5. Biến môi trường triển khai (Deployment Env)

### BackEnd (Render)
| Biến | Mô tả |
|---|---|
| `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` | Thông tin kết nối PostgreSQL trên Neon |
| `JWT_SECRET`, `JWT_EXPIRATION_MS` | Khóa ký JWT (>= 32 ký tự) và thời hạn token |
| `AGENT_BASE_URL` | URL dịch vụ Agent (`https://moveforward.onrender.com`) |
| `AGENT_INTERNAL_SECRET` | Khóa bí mật chung `X-Agent-Secret` giữa BackEnd và Agent |
| `CORS_ALLOWED_ORIGINS` | URL FrontEnd (`https://move-forward-beta.vercel.app`) |
| `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | Cấu hình SMTP gửi email nhắc lịch trước 1 tiếng |
| `APP_TIMEZONE` | Múi giờ hệ thống (`Asia/Ho_Chi_Minh`) |

### Agent (Render)
| Biến | Mô tả |
|---|---|
| `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Cấu hình LLM OpenAI-compatible / OpenRouter |
| `AGENT_INTERNAL_SECRET` | Phải khớp với `AGENT_INTERNAL_SECRET` của BackEnd |
| `MAX_STEPS` | Giới hạn bước gọi tool mỗi lượt (`3`) |
| `APP_TIMEZONE` | Múi giờ cố định cho ngày hiện tại (`Asia/Ho_Chi_Minh`) |
| `GOOGLE_PLACES_API_KEY` | Tùy chọn (trống sẽ tự fallback sang link tìm kiếm Google Maps) |

---

## 6. Kiểm thử tự động

- **Agent**: `python Agent/tests/test_agent.py`
- **BackEnd** *(H2 in-memory profile `test`)*: `mvn -f BackEnd/timetable/pom.xml test`
- **FrontEnd**: `npm run build` trong thư mục `FrontEnd`
