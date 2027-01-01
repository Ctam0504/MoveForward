package com.example.timetable.notification;

import com.example.timetable.domain.TimetableEvent;
import com.example.timetable.user.User;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Service;

import java.time.format.DateTimeFormatter;

@Service
public class EmailNotificationService {

    private static final Logger log = LoggerFactory.getLogger(EmailNotificationService.class);
    private static final DateTimeFormatter TIME_FMT = DateTimeFormatter.ofPattern("HH:mm dd/MM/yyyy");

    private final ObjectProvider<JavaMailSender> mailSenderProvider;
    private final String mailHost;
    private final String fromAddress;

    public EmailNotificationService(
            ObjectProvider<JavaMailSender> mailSenderProvider,
            @Value("${spring.mail.host:}") String mailHost,
            @Value("${app.mail.from:noreply@timetable.local}") String fromAddress
    ) {
        this.mailSenderProvider = mailSenderProvider;
        this.mailHost = mailHost;
        this.fromAddress = fromAddress;
    }

    public boolean sendOneHourEventReminder(User user, TimetableEvent event) {
        JavaMailSender mailSender = mailSenderProvider.getIfAvailable();
        if (mailSender == null || mailHost == null || mailHost.isBlank()) {
            log.warn(
                    "SMTP (MAIL_HOST) chưa được cấu hình — bỏ qua gửi mail nhắc lịch '{}' tới {}",
                    event.getTitle(),
                    user.getEmail()
            );
            return false;
        }

        SimpleMailMessage msg = new SimpleMailMessage();
        msg.setFrom(fromAddress);
        msg.setTo(user.getEmail());
        msg.setSubject("[Smart Timetable] Nhắc lịch hẹn sau 1 tiếng: " + event.getTitle());
        msg.setText("""
                Xin chào %s,

                Bạn có một lịch hẹn sắp diễn ra trong vòng 1 tiếng tới:
                - Sự kiện: %s
                - Thời gian: %s -> %s
                - Địa điểm: %s
                - Hình thức: %s

                Trân trọng,
                Smart Timetable Assistant
                """.formatted(
                user.getFullName(),
                event.getTitle(),
                event.getStartTime().format(TIME_FMT),
                event.getEndTime().format(TIME_FMT),
                event.getLocation() != null && !event.getLocation().isBlank() ? event.getLocation() : "(Chưa ghi địa điểm)",
                event.isOutdoor() ? "Ngoài trời" : "Trong nhà"
        ));

        mailSender.send(msg);
        log.info("Đã gửi mail nhắc lịch '{}' tới {}", event.getTitle(), user.getEmail());
        return true;
    }
}
