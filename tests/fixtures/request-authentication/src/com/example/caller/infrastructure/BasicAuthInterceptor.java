package com.example.caller.infrastructure;

import java.io.IOException;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

/**
 * Basic authentication through Spring's own helper; the password property
 * is reported by name, never its value.
 */
public class BasicAuthInterceptor implements ClientHttpRequestInterceptor {

    @Value("${reporting.user}")
    private String user;

    @Value("${reporting.password}")
    private String password;

    @Override
    public ClientHttpResponse intercept(HttpRequest request, byte[] body, ClientHttpRequestExecution execution)
            throws IOException {
        request.getHeaders().setBasicAuth(user, password);
        return execution.execute(request, body);
    }
}
