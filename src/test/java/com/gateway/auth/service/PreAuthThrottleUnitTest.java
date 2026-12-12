package com.gateway.auth.service;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class PreAuthThrottleUnitTest {

    @Test
    void ignoresSpoofedXForwardedForWhenTrustDisabled() {
        PreAuthThrottleService service = new PreAuthThrottleService(true, 15, 30, false, List.of("10.0.0.1"));
        MockHttpServletRequest req = new MockHttpServletRequest();
        req.setRemoteAddr("203.0.113.50");
        req.addHeader("X-Forwarded-For", "198.51.100.99");

        assertThat(service.resolveClientIp(req)).isEqualTo("203.0.113.50");
    }

    @Test
    void extractsRightmostUntrustedIpWhenTrustedProxyConfigured() {
        PreAuthThrottleService service = new PreAuthThrottleService(true, 15, 30, true, List.of("10.0.0.1", "10.0.0.2"));
        MockHttpServletRequest req = new MockHttpServletRequest();
        req.setRemoteAddr("10.0.0.2");
        req.addHeader("X-Forwarded-For", "1.2.3.4, 203.0.113.77, 10.0.0.1");

        assertThat(service.resolveClientIp(req)).isEqualTo("203.0.113.77");
    }

    @Test
    void computesTwoSecondRetryAfterAtThirtyFailuresPerMinute() {
        PreAuthThrottleService service = new PreAuthThrottleService(true, 2, 30, false, List.of());
        assertThat(service.recordFailure("192.0.2.10")).isEqualTo(0L);
        assertThat(service.recordFailure("192.0.2.10")).isEqualTo(0L);

        // 3rd attempt exhausts burst=2; at 30/min (1 token / 2s), Retry-After should be 2s
        long retryAfter = service.recordFailure("192.0.2.10");
        assertThat(retryAfter).isEqualTo(2L);
        assertThat(service.getRetryAfterSeconds("192.0.2.10")).isEqualTo(2L);
    }
}
