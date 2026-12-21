package com.example.caller.infrastructure;

import org.springframework.beans.factory.annotation.Value;

import feign.RequestInterceptor;
import feign.RequestTemplate;

/**
 * The Feign half: the header written as a literal, the key from a property.
 */
public class ApiKeyRequestInterceptor implements RequestInterceptor {

    @Value("${apikey.value}")
    private String apiKeyValue;

    @Override
    public void apply(RequestTemplate template) {
        template.header("Authorization", "Bearer " + apiKeyValue);
        template.header("Accept", "application/json");
    }
}
