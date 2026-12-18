# Experimental protocol v1 — frozen on 18 December 2026

**Language** · [Português (Brasil)](protocol-v1.md) | **English (US)**

This translation is for readers. The automation uses the [signed-off Portuguese protocol](protocol-v1.md) and its [SHA-256 manifest](protocol-v1.lock.json). A change to the frozen design requires a new version, a recorded reason and new runs of the affected scenarios. Targets remain fixed after the campaign begins.

## Final campaign

The scope was fixed before the first campaign run. The original matrix was filtered with `--cenarios C0,C2,C3,C6`. Filtering preserved the relative order in each block. Each scenario has three repetitions, for 12 runs in total.

| Block | Order |
|---|---|
| 1 | C0, C2, C3, C6 |
| 2 | C2, C6, C3, C0 |
| 3 | C3, C6, C0, C2 |

C0 is the 4 RPS baseline, C2 uses 9 RPS and C3 uses 15 RPS. C6 uses 4 RPS with 100 ms of NetEm delay on the NGINX container's eth0 interface for 180 seconds. C1 was removed. The C4 CPU and C5 memory pilots could not complete under the operational limits. Their settings (20% CPU load, 4 GiB allocation with a 5 GiB limit) remain for traceability. C7 was disabled. Pilot observations are excluded from campaign results.

## Environment and calibration

- Application revision `ae90e5b3d6a90da935e537fc92dfb1df41ac52fd`, image `tcc2-api:ae90e5b`, one Uvicorn worker. The [reference protocol](protocol-v1.md) lists the full image identifier and histogram boundaries. The workload uses n = 20000 and the expected digest in [common.env](common.env).
- Collector 0.162.0, Prometheus 3.15.0, Loki 3.7.8, Tempo 3.1.0 and Grafana 13.1.3. Sampling 100%, scrape and export intervals 5 seconds, retention 90 days.
- Acer Aspire A315-42G, Ryzen 5 3500U, WSL 2.7.11.0, Ubuntu 24.04, NAT. k6 2.3.0 runs at a constant arrival rate with a two-second timeout and no retries.
- Ramp `RAMP-20261218T145124Z` identified 20 RPS as the highest stable step and 40 RPS as the first unstable step. The [three C0 pilot IDs](protocol-v1.md) define the least favorable observed values for each target.

## Measurement and validity

Each run has a 60-second warm-up. C0, C2 and C3 have a 180-second measurement phase. C6 has three 180-second phases before, during and after the intervention. Completion time determines phase assignment. Allow at least 120 seconds between runs and verify 60 seconds of stable conditions. Abort and record a breach of the limits in [campaign.env](campaign.env).

The probe requests /work every five seconds with a two-second timeout. Success requires HTTP 200 and a matching digest. Latency uses nearest-rank percentiles on correct responses. For C6, compare P95 during the intervention with P95 before it. Recovery uses a 30-second window, a threshold of 1.2 times the baseline and a 60-second sustained interval.

Evaluate the measurement phase for C0, C2 and C3 and the intervention phase for C6. P95 must be at most 48.894 ms and P99 at most 58.402 ms. The composite error target is 0%, probe availability at least 100% and successful throughput divided by offered load at least 1.0.

Validity requires k6 exit code zero, no dropped iterations, generator CPU at or below 85%, complete probe coverage, successful export, CPU and memory samples, no container restart or OOM kill, and verified checksums. C6 also requires server start and end events and intervention exit code zero. Technical failures invalidate runs. Dropped iterations or excessive generator CPU require operator review in notes.md. See [validade.env](validade.env) and the [published appendices](../../results/tcc2-v1/).
