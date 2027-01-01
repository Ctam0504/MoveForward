package com.example.timetable.application;

import com.example.timetable.api.AgentDtos;
import com.example.timetable.api.EventDtos;
import com.example.timetable.common.BadRequestException;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.client.RestClient;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class AgentGatewayService {

    private final RestClient agentRestClient;
    private final EventService eventService;

    public AgentGatewayService(RestClient agentRestClient, EventService eventService) {
        this.agentRestClient = agentRestClient;
        this.eventService = eventService;
    }

    public AgentDtos.AgentChatResponse chatWithAgent(UUID userId, AgentDtos.AgentChatRequest request) {
        LocalDate targetDate = request.date() != null
                ? request.date()
                : LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"));
        // Forward all user events so the Agent's get_timetable(date=...) can inspect any date the user asks about.
        List<EventDtos.EventResponse> events = eventService.listEvents(userId, null);

        Map<String, Object> payload = new HashMap<>();
        payload.put("message", request.message());
        payload.put("date", targetDate.toString());
        if (request.locationHint() != null && !request.locationHint().isBlank()) {
            payload.put("location_hint", request.locationHint());
        }
        payload.put("history", request.history() != null ? request.history() : List.of());
        payload.put("timetable_context", events);

        try {
            return agentRestClient.post()
                    .uri("/chat")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(payload)
                    .retrieve()
                    .body(AgentDtos.AgentChatResponse.class);
        } catch (Exception ex) {
            throw new BadRequestException("Không thể kết nối tới dịch vụ Agent: " + ex.getMessage());
        }
    }

    @Transactional
    public AgentDtos.ConfirmActionsResponse confirmActions(
            UUID userId,
            AgentDtos.ConfirmActionsRequest request
    ) {
        List<EventDtos.EventResponse> affected = new ArrayList<>();
        List<String> deletedIds = new ArrayList<>();

        for (AgentDtos.ProposedActionDto action : request.actions()) {
            String type = action.actionType().trim().toUpperCase();
            switch (type) {
                case "CREATE" -> {
                    AgentDtos.AgentEventSnapshot after = requireAfter(action, "CREATE");
                    affected.add(eventService.createEvent(userId, toEventRequest(after)));
                }
                case "UPDATE" -> {
                    UUID targetId = parseTargetUuid(action.targetEventId(), "UPDATE");
                    AgentDtos.AgentEventSnapshot after = requireAfter(action, "UPDATE");
                    affected.add(eventService.updateEvent(userId, targetId, toEventRequest(after)));
                }
                case "DELETE" -> {
                    UUID targetId = parseTargetUuid(action.targetEventId(), "DELETE");
                    eventService.deleteEvent(userId, targetId);
                    deletedIds.add(targetId.toString());
                }
                default -> throw new BadRequestException("Loại action không hợp lệ: " + action.actionType());
            }
        }

        return new AgentDtos.ConfirmActionsResponse(
                affected.size() + deletedIds.size(),
                affected,
                deletedIds
        );
    }

    private UUID parseTargetUuid(String rawId, String type) {
        if (rawId == null || rawId.isBlank()) {
            throw new BadRequestException(type + " action requires target_event_id.");
        }
        try {
            return UUID.fromString(rawId.trim());
        } catch (IllegalArgumentException ex) {
            throw new BadRequestException("target_event_id không đúng định dạng UUID: " + rawId);
        }
    }

    private AgentDtos.AgentEventSnapshot requireAfter(AgentDtos.ProposedActionDto action, String type) {
        if (action.after() == null) {
            throw new BadRequestException(type + " action requires 'after' event payload.");
        }
        return action.after();
    }

    private EventDtos.EventRequest toEventRequest(AgentDtos.AgentEventSnapshot snap) {
        return new EventDtos.EventRequest(
                snap.title(),
                parseFlexibleDateTime(snap.startTime(), "start_time"),
                parseFlexibleDateTime(snap.endTime(), "end_time"),
                snap.location(),
                snap.isOutdoor()
        );
    }

    private LocalDateTime parseFlexibleDateTime(String raw, String fieldName) {
        if (raw == null || raw.isBlank()) {
            throw new BadRequestException("Thiếu trường thời gian: " + fieldName);
        }
        String normalized = raw.trim().replace(" ", "T");
        try {
            return OffsetDateTime.parse(normalized).toLocalDateTime();
        } catch (Exception ignored) {
        }
        try {
            return LocalDateTime.parse(normalized);
        } catch (Exception ex) {
            throw new BadRequestException(fieldName + " không đúng định dạng ISO-8601: " + raw);
        }
    }
}
