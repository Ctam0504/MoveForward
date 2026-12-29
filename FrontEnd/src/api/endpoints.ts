import { apiRequest } from "./client";
import type {
  AgentChatResponse,
  AuthResponse,
  ChatHistoryItem,
  ConfirmActionsResponse,
  EventItem,
  EventPayload,
  ProposedAction,
  ReminderItem,
  ShareLinkResponse,
  UserProfile,
} from "../types/api";

export const authApi = {
  register: (email: string, password: string, fullName: string) =>
    apiRequest<AuthResponse>(
      "/api/auth/register",
      { method: "POST", body: JSON.stringify({ email, password, fullName }) },
      false
    ),

  login: (email: string, password: string) =>
    apiRequest<AuthResponse>(
      "/api/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false
    ),

  me: () => apiRequest<UserProfile>("/api/auth/me"),
};

export const eventsApi = {
  listByDate: (date?: string) => {
    const query = date ? `?date=${encodeURIComponent(date)}` : "";
    return apiRequest<EventItem[]>(`/api/events${query}`);
  },

  create: (payload: EventPayload) =>
    apiRequest<EventItem>("/api/events", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  update: (id: string, payload: EventPayload) =>
    apiRequest<EventItem>(`/api/events/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  remove: (id: string) =>
    apiRequest<null>(`/api/events/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
};

export const agentApi = {
  chat: (
    message: string,
    date: string,
    locationHint: string,
    history: ChatHistoryItem[]
  ) =>
    apiRequest<AgentChatResponse>("/api/agent/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        date,
        location_hint: locationHint || null,
        history,
      }),
    }),

  confirm: (actions: ProposedAction[]) =>
    apiRequest<ConfirmActionsResponse>("/api/agent/confirm", {
      method: "POST",
      body: JSON.stringify({ actions }),
    }),
};

export const remindersApi = {
  list: () => apiRequest<ReminderItem[]>("/api/reminders"),

  create: (eventId: string, remindAt: string, note: string) =>
    apiRequest<ReminderItem>("/api/reminders", {
      method: "POST",
      body: JSON.stringify({ eventId, remindAt, note }),
    }),

  remove: (id: string) =>
    apiRequest<null>(`/api/reminders/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
};

export const sharesApi = {
  create: (date: string | null, expiresInHours = 24) =>
    apiRequest<ShareLinkResponse>("/api/shares", {
      method: "POST",
      body: JSON.stringify({ date, expiresInHours }),
    }),

  getPublic: (token: string) =>
    apiRequest<EventItem[]>(`/api/shared/${encodeURIComponent(token)}`, {}, false),
};
