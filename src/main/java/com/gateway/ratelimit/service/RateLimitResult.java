package com.gateway.ratelimit.service;

public record RateLimitResult(
        boolean allowed,
        boolean serviceUnavailable,
        long limit,
        long remaining,
        long retryAfterSeconds,
        String mode
) {
}
