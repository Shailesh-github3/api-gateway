package com.gateway.auth.filter;

import com.gateway.apikey.entity.ApiKey;
import com.gateway.apikey.service.ApiKeyService;
import com.gateway.auth.service.PreAuthThrottleService;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

@Slf4j
public class ApiKeyAuthFilter extends OncePerRequestFilter {

    private final ApiKeyService apiKeyService;
    private final PreAuthThrottleService preAuthThrottleService;
    private static final String API_KEY_HEADER = "X-API-Key";
    private static final String API_KEY_ATTR = "API_KEY";

    public ApiKeyAuthFilter(ApiKeyService apiKeyService, PreAuthThrottleService preAuthThrottleService) {
        this.apiKeyService = apiKeyService;
        this.preAuthThrottleService = preAuthThrottleService;
    }

    public ApiKeyAuthFilter(ApiKeyService apiKeyService) {
        this(apiKeyService, null);
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain filterChain) throws ServletException, IOException {

        String clientIp = preAuthThrottleService != null
                ? preAuthThrottleService.resolveClientIp(request)
                : request.getRemoteAddr();

        // 1. Extract the raw key from the header
        String rawKey = request.getHeader(API_KEY_HEADER);

        // 2. Short-circuit if missing or malformed (length < 20)
        if (rawKey == null || rawKey.length() < ApiKeyService.KEY_PREFIX_LENGTH) {
            if (preAuthThrottleService != null && preAuthThrottleService.isThrottled(clientIp)) {
                response.setHeader("Retry-After", String.valueOf(preAuthThrottleService.getRetryAfterSeconds(clientIp)));
                sendError(response, HttpStatus.TOO_MANY_REQUESTS, "Too many invalid authentication attempts");
                return;
            }
            if (preAuthThrottleService != null) {
                preAuthThrottleService.recordFailure(clientIp);
            }
            log.warn("Authentication failed: Missing or invalid API key format");
            sendError(response, HttpStatus.UNAUTHORIZED, "Missing or invalid API key");
            return;
        }

        // 3. Trusted-cache check FIRST: cached valid tenants survive shared NAT/proxy IP exhaustion
        ApiKeyService.CacheAuthResult cacheResult = apiKeyService.verifyFromCacheOnly(rawKey);
        ApiKey apiKey;
        if (cacheResult.status() == ApiKeyService.CacheAuthStatus.HIT_VALID) {
            apiKey = cacheResult.apiKey();
        } else if (cacheResult.status() == ApiKeyService.CacheAuthStatus.HIT_INVALID) {
            if (preAuthThrottleService != null && preAuthThrottleService.isThrottled(clientIp)) {
                response.setHeader("Retry-After", String.valueOf(preAuthThrottleService.getRetryAfterSeconds(clientIp)));
                sendError(response, HttpStatus.TOO_MANY_REQUESTS, "Too many invalid authentication attempts");
                return;
            }
            if (preAuthThrottleService != null) {
                preAuthThrottleService.recordFailure(clientIp);
            }
            log.warn("Authentication failed (cached): Invalid or revoked API key for prefix: {}", rawKey.substring(0, 8));
            sendError(response, HttpStatus.UNAUTHORIZED, "Invalid or revoked API key");
            return;
        } else {
            // 4. Cache miss: enforce per-IP invalid-attempt throttle BEFORE hitting PostgreSQL
            if (preAuthThrottleService != null && preAuthThrottleService.isThrottled(clientIp)) {
                response.setHeader("Retry-After", String.valueOf(preAuthThrottleService.getRetryAfterSeconds(clientIp)));
                sendError(response, HttpStatus.TOO_MANY_REQUESTS, "Too many invalid authentication attempts");
                return;
            }
            apiKey = apiKeyService.verify(rawKey).orElse(null);
            if (apiKey == null) {
                if (preAuthThrottleService != null) {
                    preAuthThrottleService.recordFailure(clientIp);
                }
                log.warn("Authentication failed: Invalid or revoked API key for prefix: {}", rawKey.substring(0, 8));
                sendError(response, HttpStatus.UNAUTHORIZED, "Invalid or revoked API key");
                return;
            }
        }

        request.setAttribute(API_KEY_ATTR, apiKey);

        try {
            filterChain.doFilter(request, response);
        } catch (Exception e) {
            log.error("Filter chain execution failed", e);
            sendError(response, HttpStatus.INTERNAL_SERVER_ERROR, "Internal server error");
        }
    }

    private void sendError(HttpServletResponse response, HttpStatus status, String message) throws IOException {
        response.setStatus(status.value());
        response.setContentType("application/json");
        response.getWriter().write(String.format("{\"error\": \"%s\"}", message));
    }
}