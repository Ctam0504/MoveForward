package com.example.timetable.infrastructure;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class SchemaMigrationRunner implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(SchemaMigrationRunner.class);
    private final JdbcTemplate jdbcTemplate;

    public SchemaMigrationRunner(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        try {
            jdbcTemplate.execute(
                    "ALTER TABLE IF EXISTS timetable_events " +
                    "ADD COLUMN IF NOT EXISTS reminded_before_1h BOOLEAN NOT NULL DEFAULT FALSE"
            );
        } catch (Exception ex) {
            log.warn("Không thể tự động bổ sung cột reminded_before_1h: {}", ex.getMessage());
        }
    }
}
