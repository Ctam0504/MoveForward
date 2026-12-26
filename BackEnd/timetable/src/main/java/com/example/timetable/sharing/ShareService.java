package com.example.timetable.sharing;

import com.example.timetable.api.EventDtos;
import com.example.timetable.application.EventService;
import com.example.timetable.common.BadRequestException;
import com.example.timetable.common.ResourceNotFoundException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.UUID;

@Service
public class ShareService {

    public record CreateShareRequest(LocalDate date, Integer expiresInHours) {}

    public record ShareLinkResponse(String shareToken, LocalDate date, Instant expiresAt) {}

    private final ShareRepository shareRepository;
    private final EventService eventService;

    public ShareService(ShareRepository shareRepository, EventService eventService) {
        this.shareRepository = shareRepository;
        this.eventService = eventService;
    }

    @Transactional
    public ShareLinkResponse createShare(UUID userId, CreateShareRequest req) {
        TimetableShare share = new TimetableShare();
        share.setUserId(userId);
        share.setShareToken(UUID.randomUUID().toString().replace("-", ""));
        share.setTargetDate(req != null ? req.date() : null);
        if (req != null && req.expiresInHours() != null && req.expiresInHours() > 0) {
            share.setExpiresAt(Instant.now().plus(req.expiresInHours(), ChronoUnit.HOURS));
        }
        TimetableShare saved = shareRepository.save(share);
        return new ShareLinkResponse(saved.getShareToken(), saved.getTargetDate(), saved.getExpiresAt());
    }

    @Transactional(readOnly = true)
    public List<EventDtos.EventResponse> getSharedEvents(String shareToken) {
        TimetableShare share = shareRepository.findByShareToken(shareToken)
                .orElseThrow(() -> new ResourceNotFoundException("Liên kết chia sẻ không tồn tại."));
        if (share.getExpiresAt() != null && share.getExpiresAt().isBefore(Instant.now())) {
            throw new BadRequestException("Liên kết chia sẻ đã hết hạn.");
        }
        return eventService.listEvents(share.getUserId(), share.getTargetDate());
    }
}
