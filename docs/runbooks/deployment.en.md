# Framework Deployment Runbook — TCC2

**Language:** [Português (Brasil)](deployment.md) | **English (US)**

Step-by-step deployment procedure documented to enable independent reproduction.
Additional manual interventions must be recorded for deployment traceability.

## Server prerequisites
- Up-to-date Ubuntu Server 26.04 LTS; Docker Engine and the Compose plugin (official repository).
- Operator account in the `docker` and `adm` groups.
- Dedicated network: `enp2s0` with 10.10.10.1/24 (Netplan 60-lab.yaml).
- Packages: git curl jq chrony stress-ng lm-sensors iproute2 util-linux python3.

## Deployment steps
1. `git clone https://github.com/itamarsb/Observability-Engineering-Framework.git`
2. `cd Observability-Engineering-Framework && git checkout <tag-ou-commit-da-campanha>`
3. `cp .env.example .env` and set GRAFANA_ADMIN_PASSWORD, APP_VERSION, and LAB_BIND_IP.
4. `docker compose config -q` (no output = valid configuration).
5. `docker compose build api`
6. `docker compose up -d api nginx` and run functional tests (health, work, invalid parameter).
7. `docker compose up -d prometheus loki tempo grafana`
8. `docker compose up -d collector node-exporter`
9. `docker compose ps` (all services "running"/"healthy") and verify correlation (Stage 4B).
10. `sudo bash scripts/install_server_scripts.sh "$USER"` (intervention scripts and sudoers configuration).

The placeholder `<tag-ou-commit-da-campanha>` denotes the campaign tag or commit. Replace it with the actual Git reference before executing step 2. The account name and network interface above reflect the documented lab environment; independent deployments must use their corresponding local values.

## Second isolated installation on the same server (optional, for independent reproduction)
In the new clone, use a separate `.env` with `LAB_DOCKER_SUBNET=172.31.0.0/24`
and `API_IPV4=172.31.0.10` (or another available address range verified in Docker),
because `docker compose stop` does not remove the original 172.30.0.0/24 network.
The original stack must remain stopped to free the host ports
(8080/3000/9090/3100/3200/9100). Do not run scenarios against both stacks.
Run `docker compose -p tcc2-repro config -q` to validate the configuration before starting.
Run `docker compose -p tcc2-repro up -d` in the new clone while the original stack remains stopped.
The supervised intervention path is restricted to the canonical `tcc2` project. The isolated `tcc2-repro` stack is for functional reproduction only; do not run supervised interventions on it.

## Safety supervisor
After updating the repository, reinstall the root-owned scripts on the server with step 10. Before any C0–C7 scenario, set `TEMP_MAX_C` in the notebook's `experiments/scenarios/campaign.env` using the hardware's safe operating limit and measured idle conditions; no default is assumed. Verify local hwmon sensor readings and the Prometheus temperature metric. Run the following on the server, replacing the variable with the chosen numerical limit:

```bash
sudo -n /usr/local/sbin/tcc2-guard.py check "$TEMP_MAX_C"
```

The orchestrator uses `tcc2-guard.py run` for C4–C7, not the individual scripts. It checks at least 2 GiB MemAvailable and 20 GiB free disk, polls temperature/memory/disk every 2 s during interventions, prevents overlapping interventions and refuses residual netem. C5 requires vm-bytes < MemoryMax, a cap <= 6 GiB and <= half of available memory, preserving at least 2 GiB. The transient systemd service has a bounded runtime. On interruption, the orchestrator requests `tcc2-guard.py stop "$TEMP_MAX_C"`. A forced kill or power failure may still prevent cleanup; do not resume if cleanup cannot be confirmed. Check the NGINX namespace, CPU/memory units and API status locally. Offline tests do not replace pilot verification on the physical server. The ramp is not continuously monitored by this intervention supervisor.

## Manually remove the network delay (netem)
If the C6 scenario script is interrupted before cleanup, remove the rule from eth0 in the
NGINX container and use `tc qdisc show` to confirm that it has been removed:

```bash
sudo bash -c 'PID=$(docker inspect -f "{{.State.Pid}}" $(docker ps -q --filter label=com.docker.compose.project=tcc2 --filter label=com.docker.compose.service=nginx)); nsenter -t "$PID" -n tc qdisc del dev eth0 root; nsenter -t "$PID" -n tc qdisc show dev eth0'
```

## Stop the stack without losing data
`docker compose stop` (NEVER use `docker compose down -v`, which deletes the volumes).

---

[Return to the documentation index](../README.en.md)
