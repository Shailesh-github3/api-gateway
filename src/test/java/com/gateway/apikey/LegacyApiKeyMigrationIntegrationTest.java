package com.gateway.apikey;

import com.gateway.BaseIntegrationTest;
import com.gateway.apikey.entity.ApiKey;
import com.gateway.apikey.repository.ApiKeyRepository;
import com.gateway.common.util.HashUtil;
import com.gateway.common.util.KeyGenerator;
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

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import static org.assertj.core.api.Assertions.assertThat;

@AutoConfigureTestRestTemplate
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class LegacyApiKeyMigrationIntegrationTest extends BaseIntegrationTest {

    @LocalServerPort
    private int port;

    @Autowired
    private TestRestTemplate restTemplate;

    @Autowired
    private ApiKeyRepository apiKeyRepository;

    @Autowired
    private KeyGenerator keyGenerator;

    @Autowired
    private HashUtil hashUtil;

    private String url(String path) {
        return "http://localhost:" + port + path;
    }

    private ResponseEntity<String> callExampleResource(String rawKey) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-API-Key", rawKey);
        return restTemplate.exchange(
                url("/v1/example-resource"),
                HttpMethod.GET,
                new HttpEntity<>(headers),
                String.class
        );
    }

    private ApiKey insertLegacy12CharKey(String rawKey, boolean revoked, long ownerId) {
        ApiKey legacy = new ApiKey();
        legacy.setOwnerId(ownerId);
        legacy.setKeyPrefix(rawKey.substring(0, 12));
        legacy.setKeyHash(hashUtil.hash(rawKey));
        legacy.setTier("PRO");
        legacy.setScopes(new String[]{"read"});
        legacy.setRevoked(revoked);
        return apiKeyRepository.saveAndFlush(legacy);
    }

    @Test
    void legacy12CharKeyAuthenticatesAndLazilyUpgradesTo20CharPrefix() {
        String rawKey = keyGenerator.generate();
        ApiKey saved = insertLegacy12CharKey(rawKey, false, 101L);
        assertThat(saved.getKeyPrefix()).hasSize(12);

        ResponseEntity<String> resp = callExampleResource(rawKey);
        assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);

        ApiKey reloaded = apiKeyRepository.findById(saved.getId()).orElseThrow();
        assertThat(reloaded.getKeyPrefix()).isEqualTo(rawKey.substring(0, 20));
        assertThat(reloaded.getKeyPrefix()).hasSize(20);
    }

    @Test
    void wrongSecretWithLegacyPrefixIsRejectedAndDoesNotUpgradePrefix() {
        String rawKey = keyGenerator.generate();
        ApiKey saved = insertLegacy12CharKey(rawKey, false, 102L);
        String wrongSecret = rawKey.substring(0, 20) + "AAAAAAAAAAAAAAAAAAAA";

        ResponseEntity<String> resp = callExampleResource(wrongSecret);
        assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);

        ApiKey reloaded = apiKeyRepository.findById(saved.getId()).orElseThrow();
        assertThat(reloaded.getKeyPrefix()).isEqualTo(rawKey.substring(0, 12));
    }

    @Test
    void revokedLegacy12CharKeyRemainsRejectedAndDoesNotUpgradePrefix() {
        String rawKey = keyGenerator.generate();
        ApiKey saved = insertLegacy12CharKey(rawKey, true, 103L);

        ResponseEntity<String> resp = callExampleResource(rawKey);
        assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);

        ApiKey reloaded = apiKeyRepository.findById(saved.getId()).orElseThrow();
        assertThat(reloaded.getKeyPrefix()).isEqualTo(rawKey.substring(0, 12));
    }

    @Test
    void concurrentLegacyAuthenticationsSucceedWithoutMigrationErrors() throws Exception {
        String rawKey = keyGenerator.generate();
        ApiKey saved = insertLegacy12CharKey(rawKey, false, 104L);

        int threads = 8;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch startGate = new CountDownLatch(1);
        List<Future<HttpStatus>> futures = new ArrayList<>();

        for (int i = 0; i < threads; i++) {
            Callable<HttpStatus> task = () -> {
                startGate.await();
                return (HttpStatus) callExampleResource(rawKey).getStatusCode();
            };
            futures.add(pool.submit(task));
        }

        startGate.countDown();
        for (Future<HttpStatus> f : futures) {
            assertThat(f.get()).isEqualTo(HttpStatus.OK);
        }
        pool.shutdown();

        ApiKey reloaded = apiKeyRepository.findById(saved.getId()).orElseThrow();
        assertThat(reloaded.getKeyPrefix()).isEqualTo(rawKey.substring(0, 20));
    }
}
