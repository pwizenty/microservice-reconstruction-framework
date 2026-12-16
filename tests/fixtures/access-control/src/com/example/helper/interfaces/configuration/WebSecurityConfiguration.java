package com.example.helper.interfaces.configuration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.expression.WebExpressionAuthorizationManager;

/**
 * A chain the reader cannot read: the patterns come from a method, and the
 * grant is an expression. Both must be reported as unresolved, not as open
 * and not as guarded. No @EnableWebSecurity: the bean's return type is what
 * makes this a security configuration.
 */
@Configuration
public class WebSecurityConfiguration {
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers(publicPaths()).permitAll()
                .anyRequest().access(new WebExpressionAuthorizationManager("hasRole('USER') and hasIpAddress('10.0.0.0/8')"))
        );
        return http.build();
    }

    private String[] publicPaths() {
        return new String[] {"/public/**"};
    }
}
