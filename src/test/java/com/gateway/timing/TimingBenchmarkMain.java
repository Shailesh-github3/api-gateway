package com.gateway.timing;

import java.io.BufferedWriter;
import java.io.FileWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

/**
 * Real JVM microbenchmark for RQ2a: compares String.equals() vs MessageDigest.isEqual()
 * across mismatch positions on 64-character SHA-256 hex digests (matching HashUtil.verify).
 * Uses randomized position ordering and batched timing (1,000 ops/sample) to eliminate
 * JIT warm-up ordering bias and timer quantization.
 */
public class TimingBenchmarkMain {

    private static final int WARMUP_ITERS = 100_000;
    private static final int SAMPLES = 500;
    private static final int BATCH_SIZE = 1_000;
    private static final int[] POSITIONS = {0, 8, 16, 24, 32, 40, 48, 56, 63};

    public static volatile boolean blackhole;

    public static void main(String[] args) throws Exception {
        String outPath = args.length > 0 ? args[0] : "rq2a_real_timing.csv";

        byte[] refBytes = MessageDigest.getInstance("SHA-256")
                .digest("sk_live_reference_key_for_timing_benchmark".getBytes(StandardCharsets.UTF_8));
        String refHex = bytesToHex(refBytes);
        byte[] refHexBytes = refHex.getBytes(StandardCharsets.UTF_8);

        String[] candidates = new String[POSITIONS.length];
        byte[][] candidateBytes = new byte[POSITIONS.length][];
        for (int i = 0; i < POSITIONS.length; i++) {
            candidates[i] = mutateHex(refHex, POSITIONS[i]);
            candidateBytes[i] = candidates[i].getBytes(StandardCharsets.UTF_8);
        }

        // Full warmup across all positions
        for (int i = 0; i < WARMUP_ITERS; i++) {
            int idx = i % POSITIONS.length;
            blackhole = refHex.equals(candidates[idx]);
            blackhole = MessageDigest.isEqual(refHexBytes, candidateBytes[idx]);
        }

        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < POSITIONS.length; i++) {
            order.add(i);
        }
        Random rng = new Random(42);

        try (BufferedWriter writer = new BufferedWriter(new FileWriter(outPath))) {
            writer.write("method,mismatch_pos,sample_id,ns_per_op\n");

            for (int s = 0; s < SAMPLES; s++) {
                Collections.shuffle(order, rng);
                for (int idx : order) {
                    int pos = POSITIONS[idx];
                    String cand = candidates[idx];
                    byte[] candBytes = candidateBytes[idx];

                    long t0 = System.nanoTime();
                    boolean r1 = false;
                    for (int b = 0; b < BATCH_SIZE; b++) {
                        r1 ^= refHex.equals(cand);
                    }
                    long t1 = System.nanoTime();
                    blackhole = r1;
                    writer.write(String.format("String.equals(),%d,%d,%.3f%n", pos, s, (t1 - t0) / (double) BATCH_SIZE));

                    long t2 = System.nanoTime();
                    boolean r2 = false;
                    for (int b = 0; b < BATCH_SIZE; b++) {
                        r2 ^= MessageDigest.isEqual(refHexBytes, candBytes);
                    }
                    long t3 = System.nanoTime();
                    blackhole = r2;
                    writer.write(String.format("MessageDigest.isEqual(),%d,%d,%.3f%n", pos, s, (t3 - t2) / (double) BATCH_SIZE));
                }
            }
        } catch (IOException e) {
            throw new RuntimeException(e);
        }

        System.out.println("RQ2a randomized batched timing benchmark written to: " + outPath);
    }

    private static String mutateHex(String hex, int pos) {
        char[] chars = hex.toCharArray();
        chars[pos] = (chars[pos] == '0') ? '1' : '0';
        return new String(chars);
    }

    private static String bytesToHex(byte[] bytes) {
        StringBuilder sb = new StringBuilder(2 * bytes.length);
        for (byte b : bytes) {
            String h = Integer.toHexString(0xff & b);
            if (h.length() == 1) sb.append('0');
            sb.append(h);
        }
        return sb.toString();
    }
}
