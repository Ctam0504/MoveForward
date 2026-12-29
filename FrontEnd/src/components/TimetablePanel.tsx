import { useMemo, useState } from "react";
import { eventsApi, remindersApi, sharesApi } from "../api/endpoints";
import type { EventItem, EventPayload, ReminderItem } from "../types/api";
import { EventModal } from "./EventModal";

interface TimetablePanelProps {
  date: string;
  onDateChange: (nextDate: string) => void;
  events: EventItem[];
  reminders: ReminderItem[];
  loading: boolean;
  onRefresh: () => Promise<void>;
}

const WEEKDAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
const HOURS = Array.from({ length: 17 }, (_, i) => i + 6); // 06:00 -> 22:00

function shiftDate(isoDate: string, deltaDays: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(y, m - 1, d + deltaDays);
  const mm = String(dt.getMonth() + 1).padStart(2, "0");
  const dd = String(dt.getDate()).padStart(2, "0");
  return `${dt.getFullYear()}-${mm}-${dd}`;
}

function getMonthGrid(isoDate: string): Array<{ iso: string; day: number; inMonth: boolean }> {
  const [y, m] = isoDate.split("-").map(Number);
  const firstDay = new Date(y, m - 1, 1);
  const startOffset = (firstDay.getDay() + 6) % 7; // Monday = 0
  const gridStart = new Date(y, m - 1, 1 - startOffset);

  return Array.from({ length: 42 }, (_, idx) => {
    const dt = new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + idx);
    const mm = String(dt.getMonth() + 1).padStart(2, "0");
    const dd = String(dt.getDate()).padStart(2, "0");
    return {
      iso: `${dt.getFullYear()}-${mm}-${dd}`,
      day: dt.getDate(),
      inMonth: dt.getMonth() === m - 1,
    };
  });
}

function formatMonthTitle(isoDate: string): string {
  const [y, m] = isoDate.split("-").map(Number);
  return `Tháng ${m}, ${y}`;
}

function formatTimeRange(startIso: string, endIso: string): string {
  return `${startIso.slice(11, 16)} – ${endIso.slice(11, 16)}`;
}

export function TimetablePanel({
  date,
  onDateChange,
  events,
  reminders,
  loading,
  onRefresh,
}: TimetablePanelProps) {
  const [modalOpen, setModalOpen] = useState(false);
  const [editingEvent, setEditingEvent] = useState<EventItem | null>(null);
  const [shareUrl, setShareUrl] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const monthCells = useMemo(() => getMonthGrid(date), [date]);

  const eventsByHour = useMemo(() => {
    const map = new Map<number, EventItem[]>();
    for (const ev of events) {
      const h = Number(ev.start_time.slice(11, 13));
      const bucket = Math.max(6, Math.min(22, Number.isNaN(h) ? 6 : h));
      const list = map.get(bucket) ?? [];
      list.push(ev);
      map.set(bucket, list);
    }
    return map;
  }, [events]);

  const handleSave = async (payload: EventPayload, existingId?: string) => {
    if (existingId) {
      await eventsApi.update(existingId, payload);
    } else {
      await eventsApi.create(payload);
    }
    await onRefresh();
  };

  const handleDelete = async (eventId: string) => {
    if (!window.confirm("Bạn có chắc muốn xóa sự kiện này?")) return;
    await eventsApi.remove(eventId);
    await onRefresh();
  };

  const handleQuickReminder = async (ev: EventItem) => {
    const startMs = new Date(ev.start_time).getTime();
    const remindAt = new Date(startMs - 30 * 60 * 1000);
    const localIso = new Date(remindAt.getTime() - remindAt.getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 19);

    await remindersApi.create(ev.id, localIso, `Nhắc trước 30 phút: ${ev.title}`);
    setStatusMsg(`Đã tạo nhắc nhở cho "${ev.title}".`);
    await onRefresh();
  };

  const handleShare = async () => {
    const res = await sharesApi.create(date, 24);
    setShareUrl(`${window.location.origin}/?share=${res.shareToken}`);
  };

  const todayIso = useMemo(() => {
    const now = new Date();
    return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  }, []);

  return (
    <section className="calendar-layout">
      {/* Left: Mini Month Calendar Book */}
      <aside className="panel mini-calendar">
        <div className="panel-header">
          <div className="month-title">{formatMonthTitle(date)}</div>
          <div className="row">
            <button
              type="button"
              className="btn sm"
              onClick={() => onDateChange(shiftDate(date, -30))}
              title="Tháng trước"
            >
              ‹
            </button>
            <button
              type="button"
              className="btn sm"
              onClick={() => onDateChange(shiftDate(date, 30))}
              title="Tháng sau"
            >
              ›
            </button>
          </div>
        </div>

        <div className="mini-grid-wrap">
          <div className="weekday-row">
            {WEEKDAYS.map((w) => (
              <div key={w} className="weekday-cell">
                {w}
              </div>
            ))}
          </div>
          <div className="days-grid">
            {monthCells.map((cell) => {
              const isSelected = cell.iso === date;
              const isToday = cell.iso === todayIso;
              return (
                <button
                  key={cell.iso}
                  type="button"
                  onClick={() => onDateChange(cell.iso)}
                  className={[
                    "day-cell",
                    !cell.inMonth ? "outside" : "",
                    isToday ? "today" : "",
                    isSelected ? "selected" : "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                >
                  {cell.day}
                </button>
              );
            })}
          </div>
        </div>

        <div className="calendar-summary">
          <div className="small muted">Ngày đang chọn</div>
          <div className="selected-date-label">{date}</div>
          <div className="small muted" style={{ marginTop: 4 }}>
            {events.length} sự kiện trong ngày
          </div>
        </div>
      </aside>

      {/* Right: Day Planner Timeline */}
      <div className="panel day-planner">
        <div className="panel-header">
          <div className="row">
            <button
              type="button"
              className="btn sm"
              onClick={() => onDateChange(shiftDate(date, -1))}
            >
              ‹ Hôm trước
            </button>
            <button
              type="button"
              className="btn sm"
              onClick={() => onDateChange(todayIso)}
            >
              Hôm nay
            </button>
            <button
              type="button"
              className="btn sm"
              onClick={() => onDateChange(shiftDate(date, 1))}
            >
              Hôm sau ›
            </button>
            <input
              type="date"
              value={date}
              onChange={(e) => onDateChange(e.target.value)}
            />
          </div>

          <div className="row">
            <button type="button" className="btn" onClick={handleShare}>
              Chia sẻ
            </button>
            <button
              type="button"
              className="btn primary"
              onClick={() => {
                setEditingEvent(null);
                setModalOpen(true);
              }}
            >
              + Thêm lịch
            </button>
          </div>
        </div>

        {shareUrl && (
          <div className="alert info">
            Link chia sẻ (24h):{" "}
            <a href={shareUrl} target="_blank" rel="noreferrer">
              {shareUrl}
            </a>
          </div>
        )}
        {statusMsg && <div className="alert success" style={{ margin: "10px 16px 0" }}>{statusMsg}</div>}

        <div className="timeline-scroll">
          {loading ? (
            <p className="muted" style={{ padding: 20 }}>Đang tải thời gian biểu...</p>
          ) : (
            <div className="timeline">
              {HOURS.map((hour) => {
                const slotEvents = eventsByHour.get(hour) ?? [];
                const hourLabel = `${String(hour).padStart(2, "0")}:00`;
                return (
                  <div key={hour} className="time-row">
                    <div className="time-gutter">{hourLabel}</div>
                    <div className="time-slot">
                      {slotEvents.map((ev) => {
                        const evReminders = reminders.filter((r) => r.eventId === ev.id);
                        return (
                          <div
                            key={ev.id}
                            className={`planner-event ${ev.is_outdoor ? "outdoor" : "indoor"}`}
                          >
                            <div className="planner-event-info">
                              <div className="event-title">
                                <span>{ev.title}</span>
                                <span className={ev.is_outdoor ? "pill outdoor" : "pill indoor"}>
                                  {ev.is_outdoor ? "Ngoài trời" : "Trong nhà"}
                                </span>
                              </div>
                              <div className="muted small">
                                {formatTimeRange(ev.start_time, ev.end_time)} •{" "}
                                {ev.location || "Chưa có địa điểm"}
                                {evReminders.length > 0 && ` • ${evReminders.length} nhắc nhở`}
                              </div>
                            </div>
                            <div className="row">
                              <button
                                type="button"
                                className="btn sm"
                                onClick={() => handleQuickReminder(ev)}
                              >
                                Nhắc nhở
                              </button>
                              <button
                                type="button"
                                className="btn sm"
                                onClick={() => {
                                  setEditingEvent(ev);
                                  setModalOpen(true);
                                }}
                              >
                                Sửa
                              </button>
                              <button
                                type="button"
                                className="btn sm danger"
                                onClick={() => handleDelete(ev.id)}
                              >
                                Xóa
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {modalOpen && (
        <EventModal
          date={date}
          initialEvent={editingEvent}
          onClose={() => setModalOpen(false)}
          onSave={handleSave}
        />
      )}
    </section>
  );
}
