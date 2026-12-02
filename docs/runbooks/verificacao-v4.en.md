# Pre-pilot verification

**Language:** [Português (Brasil)](verificacao-v4.md) | **English (US)**

This procedure establishes operational checks and analysis criteria before the definitive campaign. Physical validation remains necessary regardless of offline test approval.

## Component verification

- `run_scenario.sh`: check Git status on both machines and mark runs with k6, intervention, export, copy, or analysis failures as invalid.
- `export_run.py`: verify the export of Loki's `structured_metadata`, the handling of error responses, and the reporting of incomplete pagination.
- `analyze_run.py`: confirm the parsing of k6 JSON records and consistency with consolidation.
- `consolidate.py`: accept only runs approved in `notes.md` and block duplicate repetitions.
- `backup_volumes.sh`: verify the expected volumes, SHA-256 checksums, and restoration of services after an interruption.
- `compose.yaml` and `.env.example`: validate the parameterization of the network and the API's internal IP address, including in the redeployment environment.

## Mandatory verification before the campaign

1. Record image versions, tags, and digests; run `docker compose config` on the Mini PC.
2. Inspect Node Exporter port 9100 and firewall rules. Restrict access before using third-party networks, without interrupting Prometheus data collection.
3. Verify the three telemetry signals; correlate logs and traces by the request identifier and align aggregate metrics by time window.
4. Test the dashboard 01 queries using the labels actually exported (`job`, `http_route`, and `le`).
5. Run k6, the probe, and perturbations only during supervised pilot runs, verifying that the stressors are removed.
6. Verify the backup, hashes, and restoration to a test volume without modifying campaign data.
7. Verify the Docker subnet configuration and retain redeployment instructions for independent reproduction.
8. Record workloads, validity and recovery criteria, and protocol targets before the definitive experimental campaign.
9. Verify the classification of incomplete exports and the matching `trace_id` in Loki and Tempo records.
10. Inspect artifacts intended for publication to prevent disclosure of credentials or sensitive information.
11. Apply the additional [integrated validation](homologacao-integrada.en.md) criteria.

## Analysis criteria

Latency is measured for correct responses; errors are counted separately. Each scenario requires three valid repetitions, and pilot runs are excluded from the definitive results. The automated routine identifies some technical failures; the assessment of `dropped_iterations`, the effective load rate, probe coverage, and consistency of the applied stress must be recorded in `notes.md`.

If evidence is insufficient, keep the `PENDENTE` classification. Record the reason for `INVALIDA` before repeating a run. No scenario is qualified for the campaign solely by passing the offline tests.

**Automation compatibility:** `PENDENTE` (pending) and `INVALIDA` (invalid) are literal classification values and must remain unchanged in files consumed by the scripts.

---

[Return to the documentation index](../README.en.md)
