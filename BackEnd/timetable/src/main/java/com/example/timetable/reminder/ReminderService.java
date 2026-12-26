package com.example.timetable.reminder;

import com.example.timetable.common.ResourceNotFoundException;
import com.example.timetable.domain.TimetableEventRepository;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

@Service
public class ReminderService {

    public record CreateReminderRequest(
            @NotNull UUID eventId,
            @NotNull LocalDateTime remindAt,
            @Size(max = 255) String note
    ) {}

    public record ReminderResponse(
            UUID id,
            UUID eventId,
            LocalDateTime remindAt,
            String note,
            boolean sent
    ) {
        static ReminderResponse from(Reminder r) {
            return new ReminderResponse(r.getId(), r.getEventId(), r.getRemindAt(), r.getNote(), r.isSent());
        }
    }

    private final ReminderRepository reminderRepository;
    private final TimetableEventRepository eventRepository;

    public ReminderService(ReminderRepository reminderRepository, TimetableEventRepository eventRepository) {
        this.reminderRepository = reminderRepository;
        this.eventRepository = eventRepository;
    }

    @Transactional(readOnly = true)
    public List<ReminderResponse> listReminders(UUID userId) {
        return reminderRepository.findByUserIdOrderByRemindAtAsc(userId).stream()
                .map(ReminderResponse::from)
                .toList();
    }

    @Transactional
    public ReminderResponse createReminder(UUID userId, CreateReminderRequest req) {
        eventRepository.findByIdAndUserId(req.eventId(), userId)
                .orElseThrow(() -> new ResourceNotFoundException("Không tìm thấy sự kiện: " + req.eventId()));

        Reminder reminder = new Reminder();
        reminder.setUserId(userId);
        reminder.setEventId(req.eventId());
        reminder.setRemindAt(req.remindAt());
        reminder.setNote(req.note());
        return ReminderResponse.from(reminderRepository.save(reminder));
    }

    @Transactional
    public void deleteReminder(UUID userId, UUID reminderId) {
        Reminder reminder = reminderRepository.findByIdAndUserId(reminderId, userId)
                .orElseThrow(() -> new ResourceNotFoundException("Không tìm thấy nhắc nhở: " + reminderId));
        reminderRepository.delete(reminder);
    }
}
