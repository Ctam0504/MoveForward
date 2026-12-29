import { useCallback, useEffect, useState } from "react";
import { eventsApi, remindersApi } from "./api/endpoints";
import { AgentChatPanel } from "./components/AgentChatPanel";
import { AuthForm } from "./components/AuthForm";
import { SharedView } from "./components/SharedView";
import { TimetablePanel } from "./components/TimetablePanel";
import { AuthProvider, useAuth } from "./context/AuthContext";
import type { EventItem, ReminderItem } from "./types/api";

const SELECTED_DATE_KEY = "timetable_selected_date";

function getInitialDate(): string {
  const saved = localStorage.getItem(SELECTED_DATE_KEY);
  if (saved && /^\d{4}-\d{2}-\d{2}$/.test(saved)) {
    return saved;
  }
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
}

function Dashboard() {
  const { user, loading: authLoading, logout } = useAuth();
  const [date, setDate] = useState<string>(getInitialDate);

  const handleDateChange = useCallback((nextDate: string) => {
    localStorage.setItem(SELECTED_DATE_KEY, nextDate);
    setDate(nextDate);
  }, []);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [allEvents, setAllEvents] = useState<EventItem[]>([]);
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [loadingData, setLoadingData] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshData = useCallback(async () => {
    if (!user) return;
    setLoadingData(true);
    setLoadError(null);
    try {
      const [evDay, evAll, remList] = await Promise.all([
        eventsApi.listByDate(date),
        eventsApi.listByDate(),
        remindersApi.list().catch(() => [] as ReminderItem[]),
      ]);
      setEvents(evDay);
      setAllEvents(evAll);
      setReminders(remList);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Không thể tải dữ liệu lịch.");
    } finally {
      setLoadingData(false);
    }
  }, [user, date]);

  useEffect(() => {
    refreshData();
  }, [refreshData]);

  if (authLoading) {
    return <div className="center-screen muted">Đang kiểm tra phiên đăng nhập...</div>;
  }

  if (!user) {
    return <AuthForm />;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">Smart Timetable Assistant</div>
        <div className="row">
          <span className="muted small">
            {user.fullName} ({user.email})
          </span>
          <button type="button" className="btn sm" onClick={logout}>
            Đăng xuất
          </button>
        </div>
      </header>

      <main className="workspace-main">
        {loadError && <div className="alert error" style={{ marginBottom: 12 }}>{loadError}</div>}
        <TimetablePanel
          date={date}
          onDateChange={handleDateChange}
          events={events}
          allEvents={allEvents}
          reminders={reminders}
          loading={loadingData}
          onRefresh={refreshData}
        />
      </main>
      <AgentChatPanel date={date} onTimetableChanged={refreshData} />
    </div>
  );
}

export default function App() {
  const shareToken = new URLSearchParams(window.location.search).get("share");
  if (shareToken) {
    return <SharedView token={shareToken} />;
  }

  return (
    <AuthProvider>
      <Dashboard />
    </AuthProvider>
  );
}
