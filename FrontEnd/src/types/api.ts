export interface ApiResponse<T> {
  success: boolean;
  message?: string | null;
  data: T;
  timestamp: string;
}

export interface UserProfile {
  id: string;
  email: string;
  fullName: string;
}

export interface AuthResponse {
  token: string;
  user: UserProfile;
}

export interface EventItem {
  id: string;
  title: string;
  start_time: string;
  end_time: string;
  location: string;
  is_outdoor: boolean;
}

export interface EventPayload {
  title: string;
  start_time: string;
  end_time: string;
  location: string;
  is_outdoor: boolean;
}

export interface ChatHistoryItem {
  role: "user" | "assistant";
  content: string;
}

export type ActionType = "CREATE" | "UPDATE" | "DELETE";

export interface ProposedAction {
  action_id: string;
  action_type: ActionType;
  target_event_id: string | null;
  before: EventItem | null;
  after: EventItem | null;
}

export interface ToolTrace {
  step: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  result_summary: unknown;
  duration_ms: number;
  error?: string | null;
}

export interface AgentChatResponse {
  reply: string;
  proposed_actions: ProposedAction[];
  tool_traces: ToolTrace[];
}

export interface ConfirmActionsResponse {
  appliedCount: number;
  affectedEvents: EventItem[];
  deletedEventIds: string[];
}

export interface ReminderItem {
  id: string;
  eventId: string;
  remindAt: string;
  note: string;
  sent: boolean;
}

export interface ShareLinkResponse {
  shareToken: string;
  date: string | null;
  expiresAt: string | null;
}
