import { useState } from "react";
import type { FormEvent } from "react";
import type { EventItem, EventPayload } from "../types/api";

interface EventModalProps {
  date: string;
  initialEvent: EventItem | null;
  onClose: () => void;
  onSave: (payload: EventPayload, existingId?: string) => Promise<void>;
}

function toLocalInput(iso: string | undefined, fallbackDate: string, fallbackTime: string): string {
  if (!iso) return `${fallbackDate}T${fallbackTime}`;
  return iso.slice(0, 16);
}

export function EventModal({ date, initialEvent, onClose, onSave }: EventModalProps) {
  const [title, setTitle] = useState(initialEvent?.title ?? "");
  const [startTime, setStartTime] = useState(
    toLocalInput(initialEvent?.start_time, date, "09:00")
  );
  const [endTime, setEndTime] = useState(
    toLocalInput(initialEvent?.end_time, date, "10:00")
  );
  const [location, setLocation] = useState(initialEvent?.location ?? "");
  const [isOutdoor, setIsOutdoor] = useState(initialEvent?.is_outdoor ?? false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const normalizedStart = startTime.length === 16 ? `${startTime}:00` : startTime;
      const normalizedEnd = endTime.length === 16 ? `${endTime}:00` : endTime;
      await onSave(
        {
          title,
          start_time: normalizedStart,
          end_time: normalizedEnd,
          location,
          is_outdoor: isOutdoor,
        },
        initialEvent?.id
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể lưu sự kiện.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-backdrop">
      <div className="modal">
        <h3>{initialEvent ? "Chỉnh sửa sự kiện" : "Thêm sự kiện mới"}</h3>
        <form onSubmit={handleSubmit} className="stack">
          <label>
            Tên sự kiện
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Ví dụ: Chạy bộ, Họp nhóm..."
            />
          </label>
          <label>
            Bắt đầu
            <input
              type="datetime-local"
              required
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
            />
          </label>
          <label>
            Kết thúc
            <input
              type="datetime-local"
              required
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
            />
          </label>
          <label>
            Địa điểm
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Công viên, Phòng họp, Online..."
            />
          </label>
          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={isOutdoor}
              onChange={(e) => setIsOutdoor(e.target.checked)}
            />
            Hoạt động ngoài trời (cần theo dõi thời tiết)
          </label>

          {error && <div className="alert error">{error}</div>}

          <div className="row end">
            <button type="button" className="btn" onClick={onClose}>
              Hủy
            </button>
            <button type="submit" className="btn primary" disabled={saving}>
              {saving ? "Đang lưu..." : "Lưu"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
