package com.example.timetable.application;

import com.example.timetable.api.EventDtos;
import com.example.timetable.common.BadRequestException;
import com.example.timetable.common.ConflictException;
import com.example.timetable.common.ResourceNotFoundException;
import com.example.timetable.domain.TimetableEvent;
import com.example.timetable.domain.TimetableEventRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.util.List;
import java.util.UUID;

@Service
public class EventService {

    private final TimetableEventRepository eventRepository;

    public EventService(TimetableEventRepository eventRepository) {
        this.eventRepository = eventRepository;
    }

    @Transactional(readOnly = true)
    public List<EventDtos.EventResponse> listEvents(UUID userId, LocalDate date) {
        List<TimetableEvent> events;
        if (date != null) {
            LocalDateTime startOfDay = date.atStartOfDay();
            LocalDateTime endOfDay = date.atTime(LocalTime.MAX);
            events = eventRepository.findByUserIdAndStartTimeBetweenOrderByStartTimeAsc(
                    userId, startOfDay, endOfDay
            );
        } else {
            events = eventRepository.findByUserIdOrderByStartTimeAsc(userId);
        }
        return events.stream().map(EventDtos.EventResponse::from).toList();
    }

    @Transactional(readOnly = true)
    public EventDtos.EventResponse getEvent(UUID userId, UUID eventId) {
        TimetableEvent event = findOwnedEvent(userId, eventId);
        return EventDtos.EventResponse.from(event);
    }

    @Transactional
    public EventDtos.EventResponse createEvent(UUID userId, EventDtos.EventRequest req) {
        validateTimeRange(req.startTime(), req.endTime());
        ensureNoOverlap(userId, req.startTime(), req.endTime(), null);

        TimetableEvent event = new TimetableEvent();
        event.setUserId(userId);
        applyFields(event, req);
        return EventDtos.EventResponse.from(eventRepository.save(event));
    }

    @Transactional
    public EventDtos.EventResponse updateEvent(UUID userId, UUID eventId, EventDtos.EventRequest req) {
        TimetableEvent event = findOwnedEvent(userId, eventId);
        validateTimeRange(req.startTime(), req.endTime());
        ensureNoOverlap(userId, req.startTime(), req.endTime(), eventId);

        if (!req.startTime().equals(event.getStartTime())) {
            event.setRemindedBefore1h(false);
        }
        applyFields(event, req);
        return EventDtos.EventResponse.from(eventRepository.save(event));
    }

    @Transactional
    public void deleteEvent(UUID userId, UUID eventId) {
        TimetableEvent event = findOwnedEvent(userId, eventId);
        eventRepository.delete(event);
    }

    private TimetableEvent findOwnedEvent(UUID userId, UUID eventId) {
        return eventRepository.findByIdAndUserId(eventId, userId)
                .orElseThrow(() -> new ResourceNotFoundException("Không tìm thấy sự kiện: " + eventId));
    }

    private void validateTimeRange(LocalDateTime startTime, LocalDateTime endTime) {
        if (!startTime.isBefore(endTime)) {
            throw new BadRequestException("Thời gian bắt đầu phải nhỏ hơn thời gian kết thúc.");
        }
    }

    private void ensureNoOverlap(
            UUID userId,
            LocalDateTime startTime,
            LocalDateTime endTime,
            UUID excludeId
    ) {
        List<TimetableEvent> conflicts = eventRepository.findOverlappingEvents(
                userId, startTime, endTime, excludeId
        );
        if (!conflicts.isEmpty()) {
            TimetableEvent first = conflicts.get(0);
            throw new ConflictException(
                    "Trùng lịch với sự kiện '" + first.getTitle() + "' ("
                            + first.getStartTime() + " - " + first.getEndTime() + ")"
            );
        }
    }

    private void applyFields(TimetableEvent event, EventDtos.EventRequest req) {
        event.setTitle(req.title().trim());
        event.setStartTime(req.startTime());
        event.setEndTime(req.endTime());
        event.setLocation(req.location());
        event.setOutdoor(req.isOutdoor());
    }
}
