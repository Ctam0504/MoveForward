package com.example.timetable.api;

import com.example.timetable.application.AgentGatewayService;
import com.example.timetable.common.ApiResponse;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.UUID;

@RestController
@RequestMapping("/api/agent")
public class AgentController {

    private final AgentGatewayService agentGatewayService;

    public AgentController(AgentGatewayService agentGatewayService) {
        this.agentGatewayService = agentGatewayService;
    }

    @PostMapping("/chat")
    public ResponseEntity<ApiResponse<AgentDtos.AgentChatResponse>> chat(
            Authentication authentication,
            @Valid @RequestBody AgentDtos.AgentChatRequest request
    ) {
        return ResponseEntity.ok(
                ApiResponse.ok(agentGatewayService.chatWithAgent(UUID.fromString(authentication.getName()), request))
        );
    }

    @PostMapping("/confirm")
    public ResponseEntity<ApiResponse<AgentDtos.ConfirmActionsResponse>> confirm(
            Authentication authentication,
            @Valid @RequestBody AgentDtos.ConfirmActionsRequest request
    ) {
        return ResponseEntity.ok(
                ApiResponse.ok(
                        "Đã áp dụng các thay đổi được xác nhận",
                        agentGatewayService.confirmActions(UUID.fromString(authentication.getName()), request)
                )
        );
    }
}
