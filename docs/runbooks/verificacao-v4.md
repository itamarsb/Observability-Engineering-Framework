# Verificação pré-piloto

**Idioma:** **Português (Brasil)** | [English (US)](verificacao-v4.en.md)

Este procedimento estabelece verificações operacionais e critérios de análise anteriores à campanha definitiva. A validação em hardware real é necessária, independentemente da aprovação dos testes offline.

## Verificações dos componentes

- `run_scenario.sh`: verificar o estado do Git nas duas máquinas e marcar falhas de k6, intervenção, exportação, cópia e análise como execuções inválidas.
- `export_run.py`: conferir a exportação de `structured_metadata` do Loki, o tratamento de respostas de erro e a sinalização de paginação incompleta.
- `analyze_run.py`: confirmar a interpretação dos registros JSON do k6 e a consistência com a consolidação.
- `consolidate.py`: aceitar apenas execuções aprovadas em `notes.md` e bloquear repetições duplicadas.
- `backup_volumes.sh`: conferir os volumes esperados, as somas SHA-256 e a religação dos serviços após uma interrupção.
- `compose.yaml` e `.env.example`: validar a parametrização da rede e do IP interno da API, inclusive no ambiente de reimplantação.

## Verificações obrigatórias antes da campanha

1. Registrar as versões, tags e digests das imagens; executar `docker compose config` no Mini PC.
2. Examinar a porta 9100 do Node Exporter e as regras de firewall. Restringir o acesso antes de usar redes de terceiros, sem interromper a coleta do Prometheus.
3. Confirmar a emissão dos três sinais; correlacionar logs e traces pelo identificador da mesma requisição e alinhar as métricas agregadas pela janela temporal.
4. Testar as consultas do painel 01 com os rótulos efetivamente exportados (`job`, `http_route` e `le`).
5. Executar k6, sonda e perturbações somente em pilotos acompanhados, verificando a remoção dos estressores.
6. Conferir o backup, os hashes e uma restauração em volume de teste, sem alterar dados da campanha.
7. Conferir a configuração da sub-rede Docker e preservar as instruções de reimplantação para reprodução independente.
8. Registrar as cargas, os critérios de validade e recuperação e as metas do protocolo antes da campanha definitiva.
9. Verificar a classificação de exportações incompletas e a correspondência do `trace_id` nos registros Loki e Tempo.
10. Inspecionar capturas e artefatos destinados à publicação para evitar exposição de credenciais ou informações sensíveis.
11. Aplicar os critérios adicionais de [homologação integrada](homologacao-integrada.md).

## Critérios de análise

A latência considera respostas corretas; os erros são contabilizados separadamente. Cada cenário exige três repetições válidas, e os pilotos não entram nos resultados definitivos. A rotina automática identifica algumas falhas técnicas; a avaliação de `dropped_iterations`, taxa de carga efetiva, cobertura da sonda e coerência do estresse aplicado deve constar em `notes.md`.

Em caso de evidência insuficiente, mantenha a classificação `PENDENTE`. Registre o motivo de `INVALIDA` antes de repetir um ensaio. Nenhum cenário está homologado para a campanha apenas por passar nos testes offline.

---

[Retornar ao índice da documentação](../README.md)
