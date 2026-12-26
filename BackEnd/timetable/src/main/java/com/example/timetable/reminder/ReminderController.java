package com.example.timetable.reminder;

import com.example.timetable.common.ApiResponse;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/reminders")
public class ReminderController {

    private final ReminderService reminderService;

    public ReminderController(ReminderService reminderService) {
        this.reminderService = reminderService;
    }

    @GetMapping
    public ResponseEntity<ApiResponse<List<ReminderService.ReminderResponse>>> list(Authentication authentication) {
        return ResponseEntity.ok(
                ApiResponse.ok(reminderService.listReminders(UUID.fromString(authentication.getName())))
        );
    }

    @PostMapping
    public ResponseEntity<ApiResponse<ReminderService.ReminderResponse>> create(
            Authentication authentication,
            @Valid @RequestBody ReminderService.CreateReminderRequest request
    ) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.ok(
                        "Tạo nhắc nhở thành công",
                        reminderService.createReminder(UUID.fromString(authentication.getName()), request)
                ));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<ApiResponse<Void>> delete(
            Authentication authentication,
            @PathVariable UUID id
    ) {
        reminderService.deleteReminder(UUID.fromString(authentication.getName()), id);
        return ResponseEntity.ok(ApiResponse.ok("Xóa nhắc nhở thành công", null));
    }
}
