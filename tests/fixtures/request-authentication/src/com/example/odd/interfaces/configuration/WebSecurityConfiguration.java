package com.example.odd.interfaces.configuration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

/**
 * What the reader cannot name: a filter from a helper this class does not
 * declare, in a chain limited by a matcher it cannot read.
 */
@Configuration
@EnableWebSecurity
public class WebSecurityConfiguration {

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http, FilterFactory filters) throws Exception {
        http
                .securityMatcher(apiPaths())
                .addFilterBefore(filters.build(), UsernamePasswordAuthenticationFilter.class);
        return http.build();
    }

    private String[] apiPaths() {
        return new String[] {"/api/**"};
    }
}
