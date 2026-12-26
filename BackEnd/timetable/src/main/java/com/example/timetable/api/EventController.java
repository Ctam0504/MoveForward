package com.example.timetable.api;

import com.example.timetable.application.EventService;
import com.example.timetable.common.ApiResponse;
import jakarta.validation.Valid;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/events")
public class EventController {

    private final EventService eventService;

    public EventController(EventService eventService) {
        this.eventService = eventService;
    }

    @GetMapping
    public ResponseEntity<ApiResponse<List<EventDtos.EventResponse>>> listEvents(
            Authentication authentication,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date
    ) {
        return ResponseEntity.ok(
                ApiResponse.ok(eventService.listEvents(UUID.fromString(authentication.getName()), date))
        );
    }

    @GetMapping("/{id}")
    public ResponseEntity<ApiResponse<EventDtos.EventResponse>> getEvent(
            Authentication authentication,
            @PathVariable UUID id
    ) {
        return ResponseEntity.ok(
                ApiResponse.ok(eventService.getEvent(UUID.fromString(authentication.getName()), id))
        );
    }

    @PostMapping
    public ResponseEntity<ApiResponse<EventDtos.EventResponse>> createEvent(
            Authentication authentication,
            @Valid @RequestBody EventDtos.EventRequest request
    ) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.ok(
                        "Tạo sự kiện thành công",
                        eventService.createEvent(UUID.fromString(authentication.getName()), request)
                ));
    }

    @PutMapping("/{id}")
    public ResponseEntity<ApiResponse<EventDtos.EventResponse>> updateEvent(
            Authentication authentication,
            @PathVariable UUID id,
            @Valid @RequestBody EventDtos.EventRequest request
    ) {
        return ResponseEntity.ok(
                ApiResponse.ok(
                        "Cập nhật sự kiện thành công",
                        eventService.updateEvent(UUID.fromString(authentication.getName()), id, request)
                )
        );
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<ApiResponse<Void>> deleteEvent(
            Authentication authentication,
            @PathVariable UUID id
    ) {
        eventService.deleteEvent(UUID.fromString(authentication.getName()), id);
        return ResponseEntity.ok(ApiResponse.ok("Xóa sự kiện thành công", null));
    }
}
