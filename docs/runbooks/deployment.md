# Implantacao do framework (runbook) - TCC2

**Idioma:** **Português (Brasil)** | [English (US)](deployment.en.md)

Roteiro de implantacao, documentado passo a passo para permitir a reproducao por terceiros.
Intervenções manuais adicionais devem ser registradas para garantir a rastreabilidade da implantação.

## Pre-requisitos no servidor
- Ubuntu Server 26.04 LTS atualizado; Docker Engine + plugin Compose (repositorio oficial).
- Conta de operação nos grupos `docker` e `adm`.
- Rede dedicada: `enp2s0` com 10.10.10.1/24 (netplan 60-lab.yaml).
- Pacotes: git curl jq chrony stress-ng lm-sensors iproute2 util-linux python3.

## Passos
1. `git clone https://github.com/itamarsb/Observability-Engineering-Framework.git`
2. `cd Observability-Engineering-Framework && git checkout <tag-ou-commit-da-campanha>`
3. `cp .env.example .env` e preencher GRAFANA_ADMIN_PASSWORD, APP_VERSION, LAB_BIND_IP.
4. `docker compose config -q` (sem saida = valido).
5. `docker compose build api`
6. `docker compose up -d api nginx` e testes funcionais (health, work, parametro invalido).
7. `docker compose up -d prometheus loki tempo grafana`
8. `docker compose up -d collector node-exporter`
9. `docker compose ps` (todos "running"/"healthy") e prova de correlacao (Etapa 4B).
10. `sudo bash scripts/install_server_scripts.sh "$USER"` (intervencoes + sudoers).

## Segunda instalacao isolada no mesmo servidor (opcional, para quem for reproduzir)
No clone novo, use um `.env` independente com `LAB_DOCKER_SUBNET=172.31.0.0/24`
e `API_IPV4=172.31.0.10` (ou outra faixa livre conferida no Docker),
porque `docker compose stop` nao exclui a rede original 172.30.0.0/24.
A stack original precisa permanecer parada para liberar portas do host
(8080/3000/9090/3100/3200/9100). Nao executar cenarios sobre ambas as stacks.
Confirme `docker compose -p tcc2-repro config -q` antes de subir.
`docker compose -p tcc2-repro up -d` em clone novo, com a stack original parada.
O supervisor de intervencoes exige o projeto canonico `tcc2`. A stack isolada `tcc2-repro` destina-se somente a reproducao funcional; nao execute intervencoes supervisionadas nela.

## Supervisor de seguranca
Depois de atualizar o repositorio, reinstale os scripts de propriedade root no servidor pelo passo 10. Antes de qualquer cenario C0–C7, defina `TEMP_MAX_C` em `experiments/scenarios/campaign.env` no notebook, conforme o limite seguro do hardware e as medicoes em repouso; nao existe valor padrao. Confira os sensores hwmon locais e a metrica de temperatura no Prometheus. No servidor, execute o comando abaixo, substituindo a variavel pelo limite numerico escolhido:

```bash
sudo -n /usr/local/sbin/tcc2-guard.py check "$TEMP_MAX_C"
```

O orquestrador usa `tcc2-guard.py run` para C4–C7, nao os scripts individuais. Exige MemAvailable >= 2 GiB e disco livre >= 20 GiB, verifica temperatura/memoria/disco a cada 2 s durante a intervencao, impede intervencoes simultaneas e recusa netem residual. C5 exige vm-bytes < MemoryMax, teto <= 6 GiB e <= metade da memoria disponivel, preservando >= 2 GiB. A unidade transiente do systemd tem prazo maximo. Na interrupcao, o orquestrador solicita `tcc2-guard.py stop "$TEMP_MAX_C"`. Uma finalizacao forcada ou falta de energia ainda pode impedir a limpeza; nao retome sem confirma-la. Verifique localmente o namespace do NGINX, unidades CPU/memoria e estado da API. Testes offline nao substituem pilotos na bancada fisica. A rampa nao e monitorada continuamente por este supervisor de intervencoes.

## Remover manualmente o atraso de rede (netem)
Se o script do cenario C6 for interrompido antes da limpeza, remova a regra da eth0 do
conteiner NGINX e confira com `tc qdisc show` que ela sumiu:

```bash
sudo bash -c 'PID=$(docker inspect -f "{{.State.Pid}}" $(docker ps -q --filter label=com.docker.compose.project=tcc2 --filter label=com.docker.compose.service=nginx)); nsenter -t "$PID" -n tc qdisc del dev eth0 root; nsenter -t "$PID" -n tc qdisc show dev eth0'
```

## Desligar sem perder dados
`docker compose stop` (NUNCA `docker compose down -v`, que apaga os volumes).

---

[Retornar ao índice da documentação](../README.md)
