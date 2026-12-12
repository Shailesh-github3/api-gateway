package com.gateway.ratelimit.service;

/**
 * Defines gateway behavior when the shared Redis rate-limit store
 * is unreachable, times out, or throws a connection error.
 */
public enum RateLimitFallbackMode {
    FAIL_CLOSED,
    FAIL_OPEN,
    LOCAL_FALLBACK
}
