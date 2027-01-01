package com.example.timetable.domain;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface TimetableEventRepository extends JpaRepository<TimetableEvent, UUID> {

    List<TimetableEvent> findByUserIdAndStartTimeBetweenOrderByStartTimeAsc(
            UUID userId,
            LocalDateTime from,
            LocalDateTime to
    );

    List<TimetableEvent> findByUserIdOrderByStartTimeAsc(UUID userId);

    Optional<TimetableEvent> findByIdAndUserId(UUID id, UUID userId);

    @Query("""
            SELECT e FROM TimetableEvent e
            WHERE e.userId = :userId
              AND (:excludeId IS NULL OR e.id <> :excludeId)
              AND e.startTime < :endTime
              AND e.endTime > :startTime
            ORDER BY e.startTime ASC
            """)
    List<TimetableEvent> findOverlappingEvents(
            @Param("userId") UUID userId,
            @Param("startTime") LocalDateTime startTime,
            @Param("endTime") LocalDateTime endTime,
            @Param("excludeId") UUID excludeId
    );

    @Query("""
            SELECT e FROM TimetableEvent e
            WHERE e.remindedBefore1h = false
              AND e.startTime > :now
              AND e.startTime <= :oneHourLater
            ORDER BY e.startTime ASC
            """)
    List<TimetableEvent> findEventsDueForOneHourReminder(
            @Param("now") LocalDateTime now,
            @Param("oneHourLater") LocalDateTime oneHourLater
    );
}
