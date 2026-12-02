# Coleta e correlação de evidências — TCC2

**Idioma:** Português (Brasil) | [English](evidencias.en.md)

## Automático (notebook WSL, raiz do repositório)

Ao final de cada cenário, o orquestrador exporta do servidor os JSONs de Prometheus, Loki e Tempo e grava `analysis/evidence-audit.json` e `analysis/evidence-audit.log`. Para conferir ou recalcular, defina RUN com o caminho exato da execução:

```bash
RUN="runs/campaign/COLOQUE_AQUI_O_RUN_ID_REAL"
(cd "$RUN" && sha256sum -c checksums.sha256)
python3 scripts/auditar_evidencias.py "$RUN"
```

Use runs/pilot para pilotos. Não execute o placeholder literalmente. Código 0 = correlação confirmada e métricas examinadas presentes nas fases úteis; código 2 = pendências registradas; código 1 = falha da auditoria. A auditoria não substitui a revisão do experimento. Abra o JSON e examine `run_id`, `windows_server_epoch`, `metrics`, `pairs`, `issues`, `inputs` e os hashes. Não transforme ausência de dados em zero. Uma lacuna pode refletir a própria perturbação: registre e interprete antes de decidir a validade. A geração definitiva exige pelo menos um par Loki/Tempo confirmado por execução e hashes das fontes; não exige que todos os traces tenham sido exportados. As buscas do Tempo são amostrais. Os traces adicionais são selecionados por IDs de logs da carga; a sonda (-probe) é excluída dessa correlação e das durações internas usadas nas figuras.

## Manual (Grafana no navegador do notebook)

Proposta de conjunto mínimo de capturas ilustrativas, a conferir com o manuscrito. Não repetir para todas as 18 execuções: uma execução válida representativa por demonstração, preferencialmente C4/C5/C6 selecionada pelo gerador, além das verificações pré-piloto. Mantenha os arquivos brutos de todas as execuções.

| Evidência | O que fazer | O que deve aparecer |
|:---:|:---:|:---:|
| Métricas da aplicação | Abrir o dashboard da aplicação; selecionar intervalo absoluto em UTC da execução; mostrar vazão e P95/P99 | Nome do painel, eixos, unidades, intervalo UTC |
| Recursos do host | Selecionar o mesmo intervalo no dashboard de recursos | CPU, memória disponível, unidades e intervalo |
| Integridade do pipeline | Abrir dashboard de coleta, conferir alvos e indicadores do Collector | Estado e séries disponíveis; lacunas, se existentes |
| Log | Em Explore, selecionar Loki e executar a consulta abaixo, substituindo RUN_ID | Evento request_completed, duração, run_id e trace_id |
| Trace | Em Explore, selecionar Tempo e consultar pelo trace_id copiado do par confirmado no JSON | Mesmo identificador, span HTTP e spans internos quando disponíveis |

Consulta LogQL (substitua RUN_ID pelo ID completo; não inclua o sufixo -probe):

```logql
{service_name="tcc2-api"} | run_id="RUN_ID"
```

No Explore, expanda o registro correspondente ao trace_id listado em pairs. No Tempo, use busca por Trace ID, não escolha outro trace apenas por proximidade temporal. Se os campos não aparecerem, confira structured_metadata no JSON exportado e a configuração do datasource. As métricas são agregadas por janela e não identificam a requisição individual; não acrescente run_id como rótulo de métrica. O alinhamento temporal utiliza clock_offset_s (servidor - notebook).

Use Win+Shift+S no Windows e salve PNGs originais em uma pasta local de evidências, fora dos dados brutos já selados. Sugestão: evidence/<RUN_ID>/grafana-metricas.png, grafana-host.png, grafana-coleta.png, loki-log.png, tempo-trace.png. Não capture credenciais. Registre no índice de evidências o ID, UTC, run_id, caminho, consulta, destino no artigo e o que comprova; inclua o trace_id na descrição do log e do trace. Não use capturas sintéticas como resultados.

As figuras científicas e tabelas continuam geradas por gerar_resultados.py; não substitua os PNGs de 300 DPI por screenshots. O pacote consolidado inclui evidence-audit.json, ou SINTETICO_evidence-audit.json no modo de teste. Conferir os avisos e as origens antes de inserir no Word. Os títulos e a numeração finais das capturas dependem da revisão do manuscrito.
