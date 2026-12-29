import { useState } from "react";
import type { FormEvent } from "react";
import { agentApi } from "../api/endpoints";
import type { ChatHistoryItem, ProposedAction, ToolTrace } from "../types/api";

interface ChatEntry {
  id: string;
  role: "user" | "assistant";
  content: string;
  proposedActions?: ProposedAction[];
  toolTraces?: ToolTrace[];
  applied?: boolean;
}

interface AgentChatPanelProps {
  date: string;
  onTimetableChanged: () => Promise<void>;
}

export function AgentChatPanel({ date, onTimetableChanged }: AgentChatPanelProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [locationHint, setLocationHint] = useState("Hà Nội");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatEntry[]>([]);
  const [decisions, setDecisions] = useState<Record<string, "confirm" | "reject">>({});
  const [sending, setSending] = useState(false);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pendingProposalsCount = messages.reduce(
    (sum, m) => sum + (!m.applied && m.proposedActions ? m.proposedActions.length : 0),
    0
  );

  const handleSend = async (e: FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text) return;

    setError(null);
    setFeedback(null);
    const userEntry: ChatEntry = {
      id: `u_${Date.now()}`,
      role: "user",
      content: text,
    };
    const history: ChatHistoryItem[] = messages.slice(-10).map((m) => ({
      role: m.role,
      content: m.content,
    }));

    setMessages((prev) => [...prev, userEntry]);
    setInput("");
    setSending(true);

    try {
      const res = await agentApi.chat(text, date, locationHint.trim(), history);
      setMessages((prev) => [
        ...prev,
        {
          id: `b_${Date.now()}`,
          role: "assistant",
          content: res.reply,
          proposedActions: res.proposed_actions,
          toolTraces: res.tool_traces,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể gọi Trợ lý AI.");
    } finally {
      setSending(false);
    }
  };

  const setActionDecision = (msgId: string, actionId: string, choice: "confirm" | "reject") => {
    setDecisions((prev) => ({ ...prev, [`${msgId}:${actionId}`]: choice }));
  };

  const handleApplyConfirmed = async (entry: ChatEntry) => {
    if (!entry.proposedActions?.length) return;
    const confirmed = entry.proposedActions.filter(
      (act) => decisions[`${entry.id}:${act.action_id}`] === "confirm"
    );
    if (confirmed.length === 0) {
      setError("Hãy tích 'Xác nhận' ít nhất 1 đề xuất trước khi áp dụng.");
      return;
    }

    setError(null);
    setFeedback(null);
    setConfirmingId(entry.id);

    try {
      const res = await agentApi.confirm(confirmed);
      setMessages((prev) =>
        prev.map((m) => (m.id === entry.id ? { ...m, applied: true } : m))
      );
      setFeedback(`Đã áp dụng ${res.appliedCount} thay đổi.`);
      await onTimetableChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể áp dụng thay đổi.");
    } finally {
      setConfirmingId(null);
    }
  };

  if (!isOpen) {
    return (
      <button
        type="button"
        className="mess-launcher"
        onClick={() => setIsOpen(true)}
        aria-label="Mở Trợ lý AI"
      >
        <span className="mess-icon">💬</span>
        <span>Trợ lý AI</span>
        {pendingProposalsCount > 0 && (
          <span className="mess-badge">{pendingProposalsCount}</span>
        )}
      </button>
    );
  }

  return (
    <aside className="mess-popup" aria-label="Trợ lý AI">
      <div className="mess-header">
        <div className="row">
          <div className="mess-avatar">AI</div>
          <div>
            <div className="mess-title">Trợ lý Thời gian biểu</div>
            <div className="mess-sub">qwen2.5:7b • {date}</div>
          </div>
        </div>
        <button
          type="button"
          className="mess-close"
          onClick={() => setIsOpen(false)}
          title="Thu nhỏ"
        >
          ✕
        </button>
      </div>

      <div className="mess-location-bar">
        <span className="small muted">Khu vực:</span>
        <input
          type="text"
          value={locationHint}
          onChange={(e) => setLocationHint(e.target.value)}
          placeholder="Hà Nội, TP.HCM..."
        />
      </div>

      <div className="mess-messages">
        {messages.length === 0 && (
          <div className="empty-state small">
            Hỏi nhanh: &ldquo;Chiều ngày {date} có mưa không? Gợi ý đổi lịch chạy bộ giúp mình.&rdquo;
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`chat-bubble ${msg.role}`}>
            <div className="chat-text">{msg.content}</div>

            {msg.proposedActions && msg.proposedActions.length > 0 && (
              <div className="proposals">
                {msg.proposedActions.map((act) => {
                  const key = `${msg.id}:${act.action_id}`;
                  const choice = decisions[key];
                  const ev = act.after ?? act.before;
                  return (
                    <div key={act.action_id} className="proposal-card">
                      <div className="row between">
                        <span>
                          <span className={`badge ${act.action_type}`}>{act.action_type}</span>
                          <strong>{act.action_id}</strong>
                        </span>
                      </div>

                      {ev && (
                        <div className="small muted" style={{ marginTop: 4 }}>
                          <div>
                            <strong>{ev.title}</strong> ({ev.start_time.slice(11, 16)}–
                            {ev.end_time.slice(11, 16)})
                          </div>
                          <div>
                            {ev.location || "(trống)"} •{" "}
                            {ev.is_outdoor ? "Ngoài trời" : "Trong nhà"}
                          </div>
                        </div>
                      )}

                      {!msg.applied && (
                        <div className="row" style={{ marginTop: 6 }}>
                          <label className="choice-label">
                            <input
                              type="radio"
                              name={key}
                              checked={choice === "confirm"}
                              onChange={() => setActionDecision(msg.id, act.action_id, "confirm")}
                            />
                            Xác nhận
                          </label>
                          <label className="choice-label">
                            <input
                              type="radio"
                              name={key}
                              checked={choice === "reject"}
                              onChange={() => setActionDecision(msg.id, act.action_id, "reject")}
                            />
                            Không xác nhận
                          </label>
                        </div>
                      )}
                    </div>
                  );
                })}

                {msg.applied ? (
                  <div className="alert success small">Đã áp dụng.</div>
                ) : (
                  <button
                    type="button"
                    className="btn primary sm"
                    disabled={confirmingId === msg.id}
                    onClick={() => handleApplyConfirmed(msg)}
                  >
                    {confirmingId === msg.id ? "Đang lưu..." : "Áp dụng mục đã chọn"}
                  </button>
                )}
              </div>
            )}

            {msg.toolTraces && msg.toolTraces.length > 0 && (
              <details className="traces">
                <summary>Tool traces ({msg.toolTraces.length})</summary>
                <pre>{JSON.stringify(msg.toolTraces, null, 2)}</pre>
              </details>
            )}
          </div>
        ))}
      </div>

      {error && <div className="alert error small" style={{ margin: "0 10px 6px" }}>{error}</div>}
      {feedback && <div className="alert success small" style={{ margin: "0 10px 6px" }}>{feedback}</div>}

      <form onSubmit={handleSend} className="mess-form">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Nhắn tin cho Trợ lý..."
          disabled={sending}
        />
        <button type="submit" className="btn primary sm" disabled={sending || !input.trim()}>
          {sending ? "..." : "Gửi"}
        </button>
      </form>
    </aside>
  );
}
