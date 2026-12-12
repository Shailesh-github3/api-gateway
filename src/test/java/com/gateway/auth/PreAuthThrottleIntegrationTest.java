package com.gateway.auth;

import com.gateway.BaseIntegrationTest;
import com.gateway.apikey.dto.ApiKeyCreateRequest;
import com.gateway.apikey.repository.ApiKeyRepository;
import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.resttestclient.TestRestTemplate;
import org.springframework.boot.resttestclient.autoconfigure.AutoConfigureTestRestTemplate;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

@AutoConfigureTestRestTemplate
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = {
        "gateway.auth.pre-auth-throttle.enabled=true",
        "gateway.auth.pre-auth-throttle.burst=3",
        "gateway.auth.pre-auth-throttle.failures-per-minute=30"
})
class PreAuthThrottleIntegrationTest extends BaseIntegrationTest {

    @LocalServerPort
    private int port;

    @Autowired
    private TestRestTemplate restTemplate;

    @MockitoSpyBean
    private ApiKeyRepository apiKeyRepository;

    private String url(String path) {
        return "http://localhost:" + port + path;
    }

    private ResponseEntity<String> callWithKey(String rawKey) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-API-Key", rawKey);
        return restTemplate.exchange(
                url("/v1/example-resource"),
                HttpMethod.GET,
                new HttpEntity<>(headers),
                String.class
        );
    }

    private String createKey(long ownerId, String tier) {
        ApiKeyCreateRequest req = new ApiKeyCreateRequest();
        req.setOwnerId(ownerId);
        req.setTier(tier);
        req.setScopes(new String[]{"read"});

        ResponseEntity<String> created = restTemplate
                .withBasicAuth("admin", "admin")
                .postForEntity(url("/admin/api-keys"), req, String.class);
        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        return JsonPath.read(created.getBody(), "$.apiKey");
    }

    @Test
    void cachedValidTenantsSurviveSharedIpExhaustionAndThrottledInvalidRequestsSkipDb() {
        String tenant1Key = createKey(601L, "PRO");
        String tenant2Key = createKey(602L, "PRO");

        // Warm both valid tenants into Redis cache before exhaustion
        assertThat(callWithKey(tenant1Key).getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(callWithKey(tenant2Key).getStatusCode()).isEqualTo(HttpStatus.OK);

        // First 3 invalid attempts exhaust IP burst=3 -> return 401
        for (int i = 0; i < 3; i++) {
            ResponseEntity<String> resp = callWithKey("invalid_dummy_prefix_" + i + "_0000");
            assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
        }

        // 4th invalid attempt from the same IP is throttled with 429 and Retry-After >= 1 (2s at 30/min)
        clearInvocations(apiKeyRepository);
        ResponseEntity<String> throttled = callWithKey("invalid_dummy_prefix_99_0000");
        assertThat(throttled.getStatusCode()).isEqualTo(HttpStatus.TOO_MANY_REQUESTS);
        long retryAfter = Long.parseLong(throttled.getHeaders().getFirst("Retry-After"));
        assertThat(retryAfter).isGreaterThanOrEqualTo(1L);

        // Verify throttled invalid request triggered ZERO PostgreSQL lookups
        verify(apiKeyRepository, times(0)).findByKeyPrefix(anyString());

        // CRITICAL N1 CHECK: Both valid cached tenants behind the SAME exhausted IP STILL succeed (200 OK)
        assertThat(callWithKey(tenant1Key).getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(callWithKey(tenant2Key).getStatusCode()).isEqualTo(HttpStatus.OK);
    }
}
