package com.example.guarded.interfaces.configuration;

import java.util.Arrays;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

/**
 * The shape of Lakeside Mutual's configuration classes: a whitelist constant,
 * a method-limited matcher, a role, and anyRequest().authenticated() last.
 * The CORS registrations and the filter are there to be left alone.
 */
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class WebSecurityConfiguration {
    private static final String[] AUTH_WHITELIST = {
            // -- swagger ui
            "/swagger-ui/**",
            "/v3/api-docs/**",
            // health checks
            "/actuator/**",
            "/actuator",
    };

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        final ApiKeyFilter filter = new ApiKeyFilter("X-Api-Key");
        http
                .csrf(AbstractHttpConfigurer::disable)
                .addFilter(filter)
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
                        .requestMatchers(AUTH_WHITELIST).permitAll()
                        .requestMatchers("/admin/**").hasRole("ADMIN")
                        .requestMatchers("/reports/**", "/exports/**").hasAnyAuthority("REPORT_READ", "EXPORT_READ")
                        .anyRequest().authenticated()
                );
        return http.build();
    }

    @Bean
    public UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration configuration = new CorsConfiguration();
        configuration.setAllowedOrigins(Arrays.asList("*"));
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/customers*", configuration);
        source.registerCorsConfiguration("/customers/*", configuration);
        return source;
    }
}
