package com.example.timetable.notification;

import com.example.timetable.domain.TimetableEvent;
import com.example.timetable.domain.TimetableEventRepository;
import com.example.timetable.user.User;
import com.example.timetable.user.UserRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.List;

@Component
public class EventReminderScheduler {

    private static final Logger log = LoggerFactory.getLogger(EventReminderScheduler.class);

    private final TimetableEventRepository eventRepository;
    private final UserRepository userRepository;
    private final EmailNotificationService emailService;
    private final ZoneId appZone;

    public EventReminderScheduler(
            TimetableEventRepository eventRepository,
            UserRepository userRepository,
            EmailNotificationService emailService,
            @Value("${app.timezone:Asia/Ho_Chi_Minh}") String timezone
    ) {
        this.eventRepository = eventRepository;
        this.userRepository = userRepository;
        this.emailService = emailService;
        this.appZone = ZoneId.of(timezone);
    }

    @Scheduled(fixedDelay = 60_000)
    @Transactional
    public void dispatchOneHourReminders() {
        LocalDateTime now = LocalDateTime.now(appZone);
        LocalDateTime oneHourLater = now.plusHours(1);

        List<TimetableEvent> dueEvents = eventRepository.findEventsDueForOneHourReminder(now, oneHourLater);
        for (TimetableEvent event : dueEvents) {
            User user = userRepository.findById(event.getUserId()).orElse(null);
            if (user == null) {
                event.setRemindedBefore1h(true);
                continue;
            }
            try {
                boolean sent = emailService.sendOneHourEventReminder(user, event);
                if (sent) {
                    event.setRemindedBefore1h(true);
                }
            } catch (Exception ex) {
                log.error("Lỗi gửi mail nhắc lịch '{}' cho {}: {}", event.getId(), user.getEmail(), ex.getMessage());
            }
        }
    }
}
