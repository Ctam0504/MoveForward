import { useCallback, useEffect, useState } from "react";
import { eventsApi, remindersApi } from "./api/endpoints";
import { AgentChatPanel } from "./components/AgentChatPanel";
import { AuthForm } from "./components/AuthForm";
import { SharedView } from "./components/SharedView";
import { TimetablePanel } from "./components/TimetablePanel";
import { AuthProvider, useAuth } from "./context/AuthContext";
import type { EventItem, ReminderItem } from "./types/api";

function getTodayIso(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
}

function Dashboard() {
  const { user, loading: authLoading, logout } = useAuth();
  const [date, setDate] = useState<string>(getTodayIso);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [loadingData, setLoadingData] = useState(false);

  const refreshData = useCallback(async () => {
    if (!user) return;
    setLoadingData(true);
    try {
      const [evList, remList] = await Promise.all([
        eventsApi.listByDate(date),
        remindersApi.list(),
      ]);
      setEvents(evList);
      setReminders(remList);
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
        <TimetablePanel
          date={date}
          onDateChange={setDate}
          events={events}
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
