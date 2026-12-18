# Protocolo experimental - versao v1 (CONGELADO em 18/12/2026, commit base da aplicacao ae90e5b)

**Idioma:** **Português (Brasil)** | [English (US)](protocol-v1.en.md)

> **Nota de internacionalização:** este é o protocolo de referência utilizado pelos scripts de automação. A tradução em inglês é informativa e deve ser sincronizada após a calibração e antes da publicação do protocolo congelado. Em caso de divergência, prevalece este arquivo original.

Preencha TODOS os campos antes da 1a execucao definitiva. Mudou algo? Crie protocol-v2.md,
registre o motivo e repita os cenarios afetados. Nao altere metas depois de ver resultados.

| Campo | Decisao registrada |
|---|---|
| Aplicacao | commit ae90e5b3d6a90da935e537fc92dfb1df41ac52fd; imagem tcc2-api:ae90e5b (ID sha256:3bf29099c2a86392445537ab66757f8a21361e5f2d8ccbcf1ba87aa60afc3160); n = 20000; digest esperado b8e7c92320f2bcd4365ebfe78b8ea6901477135536232c823eba2c44ccb70a7e; 1 worker Uvicorn |
| Telemetria | Collector 0.162.0; Prometheus v3.15.0; Loki 3.7.8; Tempo 3.1.0; Grafana 13.1.3; digests em versions.txt; amostragem 100%; scrape 5 s; export de metricas 5 s; buckets em segundos [0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.015, 0.02, 0.025, 0.03, 0.04, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0]; retencao 90 d |
| Gerador | notebook Acer Aspire A315-42G, Ryzen 5 3500U; WSL 2.7.11.0, Ubuntu 24.04, NAT; k6 v2.3.0; constant-arrival-rate; timeout 2 s; sem retries |
| Capacidade (rampa) | joelho em 40 RPS (P95 48.353708 ms no 1o degrau); Cap = 20 RPS (maior degrau estavel); rampa RAMP-20261218T145124Z; calculado por calibrar_taxas/1.0 |
| Demandas | C0 = R0 = 4 RPS; C2 = 9 RPS; C3 = 15 RPS; C4, C5, C6, C7 = R0 (C1 retirado do escopo) |
| Janelas | aquecimento 60 s; fase 180 s; C4-C6: antes/durante/depois de 180 s; atribuicao pelo horario de conclusao |
| Perturbacoes | C4: stress-ng --cpu 0 --cpu-load 20; C5: --vm 1 --vm-bytes 4G MemoryMax 5G; C6: netem delay 100 ms na eth0 do NGINX; C7 (opcional): API parada 60 s |
| Sonda | /work a cada 5 s; timeout 2 s; sucesso = 200 + digest; cobertura minima 100% |
| Analise | posto mais proximo; populacao do SLI de latencia = respostas corretas; erro composto; Delta P95; recuperacao (30 s / 1,2x / 60 s) |
| Validade | aplicados por scripts/revisar_execucoes.py com os limites de validade.env. Carga: k6 com codigo 0, dropped_iterations = 0 e CPU do gerador <= 85%; sonda: cobertura 100%; telemetria: exportacao sem erro, series de CPU e memoria com amostras, nenhum conteiner reiniciado ou com OOMKilled; intervencao (C4-C7): inicio e fim registrados pelo servidor e codigo 0; integridade: checksums.sha256 conferido. Falha tecnica = INVALIDA; dropped > 0 ou CPU do gerador acima do limite = inconclusiva (decisao do operador, registrada no notes.md) |
| Metas (SLO) | P95 <= 48.894 ms; P99 <= 58.402 ms; erro <= 0.0%; disponibilidade >= 100.0%; vazao/oferta >= 1.0 (fracao); run_id: C0-r01-20261218T151001Z, C0-r02-20261218T152530Z, C0-r03-20261218T153241Z; regra: limite menos favoravel dos tres pilotos C0 validos; fase util (C0, C2, C3) e fase durante (C4-C7) |
| Ordem | bloco 1: C0 C2 C3 C4 C5 C6; bloco 2: C2 C4 C6 C3 C0 C5; bloco 3: C5 C3 C6 C0 C2 C4; intervalo >= 2 min + 60 s estavel (campaign.env) |
| Seguranca | MemAvailable >= 2 GiB; disco livre >= 20 GiB; temperatura < 75 C; abortar e registrar |

## Delimitacao da campanha experimental definitiva

Escopo definido antes da primeira execucao definitiva.

- C0: referencia, 4 RPS.
- C2: carga intermediaria, 9 RPS.
- C3: carga elevada, 15 RPS.
- C6: perturbacao de rede, 4 RPS, netem de 100 ms.
- Tres repeticoes independentes por cenario.
- Total previsto: 12 execucoes validas.
- C4 e C5 excluidos da campanha definitiva em razao
  da impossibilidade de concluir os pilotos nas condicoes
  operacionais estabelecidas. Seus parametros permanecem
  registrados exclusivamente para rastreabilidade.
- C7 desabilitado.
- As medicoes dos pilotos nao integram os resultados
  da campanha definitiva.
- Os SLOs derivados dos tres pilotos C0 permanecem inalterados.

Ordem efetiva, preservando a ordem relativa da matriz original:

- Bloco 1: C0 C2 C3 C6.
- Bloco 2: C2 C6 C3 C0.
- Bloco 3: C3 C6 C0 C2.

Filtro de execucao: --cenarios C0,C2,C3,C6.
