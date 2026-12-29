import { useEffect, useState } from "react";
import { sharesApi } from "../api/endpoints";
import type { EventItem } from "../types/api";

export function SharedView({ token }: { token: string }) {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    sharesApi
      .getPublic(token)
      .then(setEvents)
      .catch((err) => setError(err instanceof Error ? err.message : "Không thể tải lịch chia sẻ."))
      .finally(() => setLoading(false));
  }, [token]);

  return (
    <div className="shared-container">
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2>Thời gian biểu được chia sẻ</h2>
            <p className="muted">Chế độ chỉ xem</p>
          </div>
          <a href="/" className="btn">
            Về trang chính
          </a>
        </div>
        <div className="panel-body">
          {loading ? (
            <p className="muted">Đang tải...</p>
          ) : error ? (
            <div className="alert error">{error}</div>
          ) : events.length === 0 ? (
            <div className="empty-state">Không có sự kiện nào trong lịch chia sẻ này.</div>
          ) : (
            <ul className="event-list">
              {events.map((ev) => (
                <li key={ev.id} className="event-card">
                  <div className="event-main">
                    <div className="event-time">
                      {ev.start_time.slice(0, 10)} | {ev.start_time.slice(11, 16)} –{" "}
                      {ev.end_time.slice(11, 16)}
                    </div>
                    <div>
                      <div className="event-title">{ev.title}</div>
                      <div className="muted small">
                        {ev.location || "Chưa có địa điểm"} •{" "}
                        {ev.is_outdoor ? "Ngoài trời" : "Trong nhà"}
                      </div>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
