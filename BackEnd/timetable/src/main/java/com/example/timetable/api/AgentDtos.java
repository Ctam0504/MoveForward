package com.example.timetable.api;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

public final class AgentDtos {

    private AgentDtos() {}

    public record ChatHistoryItem(
            @NotBlank String role,
            @NotBlank String content
    ) {}

    public record AgentChatRequest(
            @NotBlank String message,
            LocalDate date,
            @JsonProperty("location_hint") String locationHint,
            List<ChatHistoryItem> history
    ) {}

    public record AgentEventSnapshot(
            String id,
            String title,
            @JsonProperty("start_time") LocalDateTime startTime,
            @JsonProperty("end_time") LocalDateTime endTime,
            String location,
            @JsonProperty("is_outdoor") boolean isOutdoor
    ) {}

    public record ProposedActionDto(
            @JsonProperty("action_id") String actionId,
            @NotBlank @JsonProperty("action_type") String actionType,
            @JsonProperty("target_event_id") String targetEventId,
            AgentEventSnapshot before,
            AgentEventSnapshot after
    ) {}

    public record AgentChatResponse(
            String reply,
            @JsonProperty("proposed_actions") List<ProposedActionDto> proposedActions,
            @JsonProperty("tool_traces") List<Map<String, Object>> toolTraces
    ) {}

    public record ConfirmActionsRequest(
            @NotEmpty @Valid List<ProposedActionDto> actions
    ) {}

    public record ConfirmActionsResponse(
            int appliedCount,
            List<EventDtos.EventResponse> affectedEvents,
            List<String> deletedEventIds
    ) {}
}
