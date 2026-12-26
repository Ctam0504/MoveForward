package com.example.timetable.sharing;

import com.example.timetable.api.EventDtos;
import com.example.timetable.common.ApiResponse;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

@RestController
public class ShareController {

    private final ShareService shareService;

    public ShareController(ShareService shareService) {
        this.shareService = shareService;
    }

    @PostMapping("/api/shares")
    public ResponseEntity<ApiResponse<ShareService.ShareLinkResponse>> createShare(
            Authentication authentication,
            @RequestBody(required = false) ShareService.CreateShareRequest request
    ) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.ok(
                        "Tạo link chia sẻ thành công",
                        shareService.createShare(UUID.fromString(authentication.getName()), request)
                ));
    }

    @GetMapping("/api/shared/{token}")
    public ResponseEntity<ApiResponse<List<EventDtos.EventResponse>>> viewShared(
            @PathVariable String token
    ) {
        return ResponseEntity.ok(ApiResponse.ok(shareService.getSharedEvents(token)));
    }
}
