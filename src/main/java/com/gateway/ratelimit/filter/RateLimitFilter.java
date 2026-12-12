package com.gateway.ratelimit.filter;

import com.gateway.apikey.entity.ApiKey;
import com.gateway.ratelimit.service.RateLimitResult;
import com.gateway.ratelimit.service.RateLimitService;
import com.gateway.ratelimit.service.TierService;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

@Slf4j
@RequiredArgsConstructor
public class RateLimitFilter extends OncePerRequestFilter {

    private final RateLimitService rateLimitService;
    private final TierService tierService;
    private static final String API_KEY_ATTR = "API_KEY";

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain filterChain) throws ServletException, IOException {

        ApiKey apiKey = (ApiKey) request.getAttribute(API_KEY_ATTR);

        // Bypass rate limiting for unauthenticated requests (e.g., admin endpoints)
        if (apiKey == null) {
            filterChain.doFilter(request, response);
            return;
        }

        RateLimitResult result = rateLimitService.evaluate(apiKey);
        response.setHeader("X-RateLimit-Mode", result.mode());
        response.setHeader("X-RateLimit-Limit", String.valueOf(result.limit()));

        if (result.allowed()) {
            response.setHeader("X-RateLimit-Remaining", String.valueOf(result.remaining()));
            filterChain.doFilter(request, response);
            return;
        }

        if (result.serviceUnavailable()) {
            response.setHeader("Retry-After", String.valueOf(result.retryAfterSeconds()));
            response.setHeader("X-RateLimit-Remaining", "0");
            response.setStatus(HttpStatus.SERVICE_UNAVAILABLE.value());
            response.setContentType("application/json");
            response.getWriter().write("{\"error\": \"Rate limit service unavailable\"}");
            return;
        }

        response.setHeader("Retry-After", String.valueOf(result.retryAfterSeconds()));
        response.setHeader("X-RateLimit-Remaining", "0");
        response.setStatus(HttpStatus.TOO_MANY_REQUESTS.value());
        response.setContentType("application/json");
        response.getWriter().write("{\"error\": \"Rate limit exceeded\"}");
    }
}
