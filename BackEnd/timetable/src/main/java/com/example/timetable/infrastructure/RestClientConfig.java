package com.example.timetable.infrastructure;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class RestClientConfig {

    @Bean
    public RestClient agentRestClient(@Value("${app.agent.base-url}") String agentBaseUrl) {
        return RestClient.builder()
                .baseUrl(agentBaseUrl)
                .build();
    }
}
