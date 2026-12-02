#!/usr/bin/env bash
# Instala os scripts de intervencao em /usr/local/sbin (dono root, 755) e a regra sudoers
# restrita a eles. Rodar no SERVIDOR, na raiz do repositorio:  sudo bash scripts/install_server_scripts.sh itamar
set -euo pipefail
USER_NAME="${1:?informe o usuario, ex.: itamar}"
for s in tcc2-cpu tcc2-mem tcc2-net tcc2-apifail; do
  install -o root -g root -m 0755 "experiments/stress-ng/${s}.sh" "/usr/local/sbin/${s}.sh"
done
install -o root -g root -m 0755 experiments/stress-ng/tcc2-guard.py /usr/local/sbin/tcc2-guard.py
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
echo "${USER_NAME} ALL=(root) NOPASSWD: /usr/local/sbin/tcc2-guard.py" > "$TMP"
visudo -cf "$TMP"                      # valida a sintaxe antes de instalar
install -o root -g root -m 0440 "$TMP" /etc/sudoers.d/tcc2
rm -f "$TMP"
echo "Instalado. Defina TEMP_MAX_C antes do teste; use sudo -n /usr/local/sbin/tcc2-guard.py check TEMP_MAX_C (substitua pelo valor numerico)."
