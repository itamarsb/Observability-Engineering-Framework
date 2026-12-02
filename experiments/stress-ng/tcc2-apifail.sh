#!/usr/bin/env bash
# /usr/local/sbin/tcc2-apifail.sh  (dono root, modo 755) - C7 OPCIONAL (falha controlada).
# Para o conteiner da API por <duracao_s> e o religa. O NGINX continua ativo (devolve 502).
# A API tem IP fixo na rede do Compose, entao o NGINX volta a encontra-la apos o start.
# Uso: sudo /usr/local/sbin/tcc2-apifail.sh <duracao_s>
set -euo pipefail
DUR="${1:-60}"
PROJECT="${PROJECT:-tcc2}"
[[ "$DUR" =~ ^[0-9]+$ ]] && (( DUR >= 10 && DUR <= 300 )) || { echo "duracao invalida" >&2; exit 2; }
ts() { python3 -c 'import datetime as d; print(d.datetime.now(d.timezone.utc).isoformat(timespec="microseconds"))'; }
CID=$(docker ps -q --filter "label=com.docker.compose.project=${PROJECT}" \
                   --filter "label=com.docker.compose.service=api")
[[ -n "$CID" && $(wc -l <<<"$CID") -eq 1 ]] || { echo "conteiner api nao encontrado" >&2; exit 3; }

WAIT_PID=""
restart_api() {
  local rc=$?
  trap - EXIT INT TERM HUP
  if [[ -n "$WAIT_PID" ]]; then kill "$WAIT_PID" 2>/dev/null || true; fi
  if ! docker start "$CID" >&2 || [[ "$(docker inspect -f '{{.State.Running}}' "$CID")" != true ]]; then
    echo "SEGURANCA: religamento da API nao confirmado" >&2
    rc=4
  fi
  exit "$rc"
}
trap restart_api EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
echo "event,timestamp_utc,detail"
docker stop -t 2 "$CID" >&2
echo "stress_start,$(ts),api parada"
sleep "$DUR" & WAIT_PID=$!
wait "$WAIT_PID"
WAIT_PID=""
docker start "$CID" >&2
[[ "$(docker inspect -f '{{.State.Running}}' "$CID")" == true ]] || exit 4
echo "stress_end,$(ts),api religada"
trap - EXIT INT TERM HUP
