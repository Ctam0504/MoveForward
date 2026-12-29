# Smart Timetable Assistant — FrontEnd (React + TypeScript + Vite)

Giao diện người dùng viết bằng **React + TypeScript**, kết nối trực tiếp tới Spring Boot BackEnd (`http://localhost:8080` qua Vite proxy `/api`).

## Cấu trúc thư mục
- `src/types/api.ts` — Kiểu dữ liệu TypeScript khớp với BackEnd & Agent.
- `src/api/client.ts` & `src/api/endpoints.ts` — HTTP client tự động gắn JWT Bearer Token và gọi các endpoint REST.
- `src/context/AuthContext.tsx` — Quản lý phiên đăng nhập JWT.
- `src/components/`:
  - `AuthForm.tsx` — Đăng nhập / Đăng ký.
  - `TimetablePanel.tsx` & `EventModal.tsx` — Xem/thêm/sửa/xóa sự kiện theo ngày, nhắc nhở, chia sẻ lịch.
  - `AgentChatPanel.tsx` — Chat với Trợ lý AI (`qwen2.5:7b`), tích **Xác nhận / Không xác nhận** từng `proposed_action` và áp dụng xuống BackEnd (`/api/agent/confirm`).
  - `SharedView.tsx` — Xem lịch chia sẻ công khai (`/?share=<token>`).

## Cài đặt & Chạy
*(Yêu cầu cài sẵn Node.js LTS >= 18)*

```powershell
cd D:\WebAgent\FrontEnd
npm install
npm run dev
```

Mở trình duyệt tại `http://localhost:5173`.
