#!/usr/bin/env bash
# /usr/local/sbin/tcc2-net.sh  (dono root, modo 755) - chamado via sudo pelo orquestrador.
# Atraso artificial (tc netem) SOMENTE na interface eth0 do namespace de rede do conteiner
# NGINX. Nao toca na interface fisica do servidor (SSH e OTLP nao sao afetados).
# Uso: sudo /usr/local/sbin/tcc2-net.sh <duracao_s> <atraso_ms>
# Pre-requisito (uma vez): sudo modprobe sch_netem  (se faltar: linux-modules-extra-$(uname -r))
set -euo pipefail
DUR="${1:-180}"
DELAY="${2:-100}"
PROJECT="${PROJECT:-tcc2}"
[[ "$DUR" =~ ^[0-9]+$ && "$DELAY" =~ ^[0-9]+$ ]] || { echo "parametros invalidos" >&2; exit 2; }
(( DUR >= 10 && DUR <= 900 && DELAY >= 1 && DELAY <= 1000 )) || { echo "fora dos limites" >&2; exit 2; }
ts() { python3 -c 'import datetime as d; print(d.datetime.now(d.timezone.utc).isoformat(timespec="microseconds"))'; }

CID=$(docker ps -q --filter "label=com.docker.compose.project=${PROJECT}" \
                   --filter "label=com.docker.compose.service=nginx")
[[ -n "$CID" && $(wc -l <<<"$CID") -eq 1 ]] || { echo "conteiner nginx nao encontrado (ou mais de um)" >&2; exit 3; }
PID=$(docker inspect -f '{{.State.Pid}}' "$CID")
[[ "$PID" =~ ^[0-9]+$ && "$PID" -gt 1 ]] || { echo "PID invalido" >&2; exit 3; }

# Fixa o namespace original enquanto o script estiver vivo (evita reutilizar PID).
exec {NETFD}<"/proc/$PID/ns/net"
NS="/proc/$$/fd/$NETFD"
ns() { nsenter --net="$NS" "$@"; }
echo "# antes:" >&2
ns ip -br link >&2
BEFORE=$(ns tc qdisc show dev eth0)
printf '%s\n' "$BEFORE" >&2
if [[ -z "$BEFORE" || "$BEFORE" == *netem* ]]; then
  echo "qdisc indisponivel ou netem residual - abortando sem alterar" >&2; exit 4
fi
OWNED=0
WAIT_PID=""
cleanup() {
  if [[ "$OWNED" -eq 1 ]]; then
    ns tc qdisc del dev eth0 root >&2 || return 1
    local after
    after=$(ns tc qdisc show dev eth0) || return 1
    printf '%s\n' "$after" >&2
    [[ -n "$after" && "$after" != *netem* ]] || return 1
    OWNED=0
  fi
}
on_exit() {
  local rc=$?
  trap - EXIT INT TERM HUP
  if [[ -n "$WAIT_PID" ]]; then kill "$WAIT_PID" 2>/dev/null || true; fi
  if ! cleanup; then
    echo "SEGURANCA: nao foi possivel confirmar remocao do netem" >&2
    rc=4
  fi
  exit "$rc"
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

echo "event,timestamp_utc,detail"
ns tc qdisc add dev eth0 root netem delay "${DELAY}ms"
OWNED=1
echo "stress_start,$(ts),netem delay=${DELAY}ms nginx_pid=${PID}"
ns tc -s qdisc show dev eth0 >&2
sleep "$DUR" & WAIT_PID=$!
wait "$WAIT_PID"
WAIT_PID=""
ns tc -s qdisc show dev eth0 >&2
cleanup || { echo "SEGURANCA: limpeza de rede falhou" >&2; exit 4; }
echo "stress_end,$(ts),netem removido e verificado"
