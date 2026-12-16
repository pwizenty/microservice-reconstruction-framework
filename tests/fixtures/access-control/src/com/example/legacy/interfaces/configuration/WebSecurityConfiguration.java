package com.example.legacy.interfaces.configuration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableGlobalMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.WebSecurityConfigurerAdapter;

/**
 * The configuration before Spring Security 5.7: a subclass, a chain without
 * a lambda, antMatchers, and csrf().disable() at the end of the same
 * statement. One pattern comes from a single-valued constant.
 */
@Configuration
@EnableGlobalMethodSecurity(prePostEnabled = true)
public class WebSecurityConfiguration extends WebSecurityConfigurerAdapter {
    private static final String HEALTH = "/health";

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http
            .authorizeRequests()
                .antMatchers(HEALTH).permitAll()
                .antMatchers("/public/**").permitAll()
                .antMatchers(HttpMethod.POST, "/orders").hasAuthority("ORDER_WRITE")
                .anyRequest().authenticated()
                .and()
            .csrf().disable();
    }
}
