package com.example.timetable.sharing;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.util.UUID;

public interface ShareRepository extends JpaRepository<TimetableShare, UUID> {
    Optional<TimetableShare> findByShareToken(String shareToken);
}
