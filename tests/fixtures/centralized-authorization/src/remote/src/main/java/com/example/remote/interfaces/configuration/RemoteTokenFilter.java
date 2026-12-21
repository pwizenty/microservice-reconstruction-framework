package com.example.remote.interfaces.configuration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.client.RestTemplate;

public class RemoteTokenFilter extends UsernamePasswordAuthenticationFilter {

    @Value("${token.header}")
    private String tokenHeader;

    @Value("${authorization.introspection-url}")
    private String introspectionUrl;

    private final RestTemplate restTemplate = new RestTemplate();

    protected boolean allowed(HttpServletRequest request) {
        String token = request.getHeader(tokenHeader);
        return Boolean.TRUE.equals(restTemplate.postForObject(introspectionUrl, token, Boolean.class));
    }
}
