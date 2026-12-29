package com.example.timetable.infrastructure;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import java.time.Duration;

@Configuration
public class RestClientConfig {

    @Bean
    public RestClient agentRestClient(
            RestClient.Builder builder,
            @Value("${app.agent.base-url}") String agentBaseUrl,
            @Value("${app.agent.internal-secret}") String internalSecret
    ) {
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(Duration.ofSeconds(5));
        requestFactory.setReadTimeout(Duration.ofSeconds(120));

        return builder
                .baseUrl(agentBaseUrl)
                .defaultHeader("X-Agent-Secret", internalSecret)
                .requestFactory(requestFactory)
                .build();
    }
}
