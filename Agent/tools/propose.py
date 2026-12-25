from dataclasses import dataclass, field
from typing import Any

from src.schemas import EventItem, ProposedAction


@dataclass
class ProposalCollector:
    """Request-scoped buffer for proposed actions. Never writes to BackEnd."""

    known_events: dict[str, EventItem] = field(default_factory=dict)
    proposed_actions: list[ProposedAction] = field(default_factory=list)

    def _next_action_id(self) -> str:
        return f"act_{len(self.proposed_actions) + 1:02d}"

    def propose_create_event(
        self,
        title: str,
        start_time: str,
        end_time: str,
        location: str = "",
        is_outdoor: bool = False,
    ) -> dict[str, Any]:
        action = ProposedAction(
            action_id=self._next_action_id(),
            action_type="CREATE",
            target_event_id=None,
            before=None,
            after=EventItem(
                id=None,
                title=title,
                start_time=start_time,
                end_time=end_time,
                location=location,
                is_outdoor=is_outdoor,
            ),
        )
        self.proposed_actions.append(action)
        return {
            "status": "proposed",
            "action": action.model_dump(),
        }

    def propose_update_event(
        self,
        target_event_id: str,
        title: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        location: str | None = None,
        is_outdoor: bool | None = None,
    ) -> dict[str, Any]:
        before_event = self.known_events.get(target_event_id)
        if before_event is None and any(
            v is None for v in (title, start_time, end_time)
        ):
            return {
                "status": "error",
                "error": (
                    f"Không tìm thấy sự kiện '{target_event_id}' trong dữ liệu đã đọc. "
                    "Hãy gọi get_timetable trước hoặc cung cấp đầy đủ title, start_time, end_time."
                ),
            }

        after_event = EventItem(
            id=target_event_id,
            title=title if title is not None else before_event.title,
            start_time=start_time if start_time is not None else before_event.start_time,
            end_time=end_time if end_time is not None else before_event.end_time,
            location=location if location is not None else before_event.location,
            is_outdoor=is_outdoor if is_outdoor is not None else before_event.is_outdoor,
        )
        action = ProposedAction(
            action_id=self._next_action_id(),
            action_type="UPDATE",
            target_event_id=target_event_id,
            before=before_event,
            after=after_event,
        )
        self.proposed_actions.append(action)
        return {
            "status": "proposed",
            "action": action.model_dump(),
        }

    def propose_delete_event(self, target_event_id: str) -> dict[str, Any]:
        before_event = self.known_events.get(target_event_id)
        action = ProposedAction(
            action_id=self._next_action_id(),
            action_type="DELETE",
            target_event_id=target_event_id,
            before=before_event,
            after=None,
        )
        self.proposed_actions.append(action)
        return {
            "status": "proposed",
            "action": action.model_dump(),
        }
