package com.example.keyed.interfaces.configuration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

/**
 * An API-key check on every request: the filter is constructed inline, the
 * header and the accepted keys come from properties the configuration reads.
 */
@Configuration
@EnableWebSecurity
public class WebSecurityConfiguration {

    @Value("${apikey.header}")
    private String apiKeyHeader;

    @Value("${apikey.validkeys}")
    private String validAPIKeys;

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        final ApiKeyAuthFilter filter = new ApiKeyAuthFilter(apiKeyHeader);
        filter.setAuthenticationManager(new ApiKeyAuthenticationManager(validAPIKeys));
        http
                .csrf(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                .addFilter(filter)
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated()
                );
        return http.build();
    }
}
