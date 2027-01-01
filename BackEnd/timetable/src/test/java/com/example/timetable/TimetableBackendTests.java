package com.example.timetable;

import com.example.timetable.notification.EmailNotificationService;
import com.example.timetable.notification.EventReminderScheduler;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.time.LocalDateTime;
import java.time.ZoneId;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class TimetableBackendTests {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private EventReminderScheduler reminderScheduler;

    @MockitoBean
    private EmailNotificationService emailNotificationService;

    @Test
    void fullRestFlowAndOverlapAndAgentConfirm() throws Exception {
        // 1. Health
        mockMvc.perform(get("/api/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("ok"));

        // 2. Register user & extract JWT
        MvcResult regRes = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "email": "tester@example.com",
                                  "password": "password123",
                                  "fullName": "Tester"
                                }
                                """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.token").isNotEmpty())
                .andReturn();

        JsonNode regJson = objectMapper.readTree(regRes.getResponse().getContentAsString());
        String token = regJson.path("data").path("token").asText();

        // 3. Create event
        MvcResult createRes = mockMvc.perform(post("/api/events")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "title": "Chạy bộ",
                                  "start_time": "2026-12-26T17:00:00",
                                  "end_time": "2026-12-26T18:00:00",
                                  "location": "Công viên",
                                  "is_outdoor": true
                                }
                                """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.title").value("Chạy bộ"))
                .andReturn();

        String eventId = objectMapper.readTree(createRes.getResponse().getContentAsString())
                .path("data").path("id").asText();

        // 4. Overlapping event returns 409 Conflict
        mockMvc.perform(post("/api/events")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "title": "Họp nhóm",
                                  "start_time": "2026-12-26T17:30:00",
                                  "end_time": "2026-12-26T18:30:00",
                                  "location": "Online",
                                  "is_outdoor": false
                                }
                                """))
                .andExpect(status().isConflict());

        // 5. Confirm Agent UPDATE action
        mockMvc.perform(post("/api/agent/confirm")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "actions": [
                                    {
                                      "action_id": "act_01",
                                      "action_type": "UPDATE",
                                      "target_event_id": "%s",
                                      "after": {
                                        "title": "Chạy bộ",
                                        "start_time": "2026-12-26T18:30:00",
                                        "end_time": "2026-12-26T19:30:00",
                                        "location": "Phòng gym",
                                        "is_outdoor": false
                                      }
                                    }
                                  ]
                                }
                                """.formatted(eventId)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.appliedCount").value(1))
                .andExpect(jsonPath("$.data.affectedEvents[0].location").value("Phòng gym"));

        // 6. Share timetable & read publicly
        MvcResult shareRes = mockMvc.perform(post("/api/shares")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"date": "2026-12-26", "expiresInHours": 24}
                                """))
                .andExpect(status().isCreated())
                .andReturn();

        String shareToken = objectMapper.readTree(shareRes.getResponse().getContentAsString())
                .path("data").path("shareToken").asText();

        mockMvc.perform(get("/api/shared/" + shareToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data[0].location").value("Phòng gym"));

        // 7. Create an event 40 minutes from now and verify 1-hour-before email scheduler triggers
        when(emailNotificationService.sendOneHourEventReminder(any(), any())).thenReturn(true);
        LocalDateTime soonStart = LocalDateTime.now(ZoneId.of("Asia/Ho_Chi_Minh")).plusMinutes(40).withNano(0);
        LocalDateTime soonEnd = soonStart.plusHours(1);
        mockMvc.perform(post("/api/events")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "title": "Họp gấp",
                                  "start_time": "%s",
                                  "end_time": "%s",
                                  "location": "Zoom",
                                  "is_outdoor": false
                                }
                                """.formatted(soonStart, soonEnd)))
                .andExpect(status().isCreated());

        reminderScheduler.dispatchOneHourReminders();
        verify(emailNotificationService, atLeastOnce()).sendOneHourEventReminder(any(), any());
    }
}
