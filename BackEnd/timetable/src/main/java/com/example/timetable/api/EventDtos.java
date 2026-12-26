package com.example.timetable.api;

import com.example.timetable.domain.TimetableEvent;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.time.LocalDateTime;
import java.util.UUID;

public final class EventDtos {

    private EventDtos() {}

    public record EventRequest(
            @NotBlank @Size(max = 200) String title,
            @NotNull @JsonProperty("start_time") LocalDateTime startTime,
            @NotNull @JsonProperty("end_time") LocalDateTime endTime,
            @Size(max = 255) String location,
            @JsonProperty("is_outdoor") boolean isOutdoor
    ) {}

    public record EventResponse(
            UUID id,
            String title,
            @JsonProperty("start_time") LocalDateTime startTime,
            @JsonProperty("end_time") LocalDateTime endTime,
            String location,
            @JsonProperty("is_outdoor") boolean isOutdoor
    ) {
        public static EventResponse from(TimetableEvent event) {
            return new EventResponse(
                    event.getId(),
                    event.getTitle(),
                    event.getStartTime(),
                    event.getEndTime(),
                    event.getLocation(),
                    event.isOutdoor()
            );
        }
    }
}
