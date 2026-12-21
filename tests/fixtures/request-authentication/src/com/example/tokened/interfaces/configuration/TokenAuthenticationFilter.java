package com.example.tokened.interfaces.configuration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

public class TokenAuthenticationFilter extends UsernamePasswordAuthenticationFilter {

    @Value("${token.header}")
    private String tokenHeader;

    @Value("${token.expiration}")
    private long expiration;

    protected String tokenOf(HttpServletRequest request) {
        return request.getHeader(tokenHeader);
    }
}
