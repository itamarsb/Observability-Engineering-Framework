# Homologação integrada — Rodada 07

## Gate offline (GitHub Actions ou WSL)

Na raiz do repositório, execute `python3 -m unittest discover -s tests -v`. Os testes usam fixtures sintéticas, comandos falsos e mocks, sem gerar carga no Mini PC. Verifique o resultado da suíte completa no commit que será integrado. Não confundir aprovação offline com homologação da bancada. O pacote sintético não constitui evidência científica.

## Gate de bancada — ainda pendente

| Passo | Ação | Critério para avançar |
|:---:|:---:|:---:|
| 1 | Sincronizar notebook e servidor; reinstalar scripts pelo runbook de implantação | Mesma revisão do código; scripts instalados conferidos pelo verificador |
| 2 | Confirmar sensores, limite térmico documentado, memória, disco, relógios e alvos do Prometheus | Nenhuma pendência de segurança; limite térmico ainda não definido |
| 3 | Testar aplicação, sonda e os três sinais de telemetria | Digest correto; correlação Loki/Tempo confirmada |
| 4 | Executar rampa supervisionada presencialmente, revisar capacidade e definir taxas | Não confundir saturação do gerador com capacidade do servidor; monitorar temperatura manualmente durante a rampa |
| 5 | Executar os três pilotos C0 e revisar validade; calcular SLOs | Cobertura da sonda integral, parâmetros compatíveis, três IDs selecionados |
| 6 | Realizar pilotos de C4 (CPU), C5 (memória) e C6 (rede), separadamente, via orquestrador | Eventos completos; recursos dentro dos limites; retorno zero; recuperação e limpeza verificadas |
| 7 | Registrar justificativas, selar e versionar protocolo | Selo válido e árvores limpas; não usar valores provisórios |
| 8 | Executar campanha e revisar todas as tentativas | 18 válidas (C7 fora do plano principal); sem pendências |
| 9 | Gerar resultados e conferir origens | Reanálise independente concorda byte a byte com phases.csv, windows.csv e summary.json; pacote completo |

A verificação dos scripts instalados é automática nos cenários: `server-tools.json` contém a versão do Stress-NG e os hashes locais conferidos via SSH. Uma divergência bloqueia o ensaio; reinstale a versão correta antes de retomar. Para C4/C5, o pacote real exige também `events-server.csv`, `intervention.log` e `server/stress-units.log` cobertos pelos checksums e logs não vazios. Uma tentativa abortada é preservada; confirme limpeza local antes de continuar. Em caso de desligamento abrupto ou SIGKILL não há garantia de execução dos traps.

## Evidência manual representativa do Stress-NG

Escolha uma execução **real válida** C4 (ou C5), preferencialmente a indicada em `escolhas.json` do pacote. No notebook WSL, na raiz, use o caminho real, substituindo o texto de exemplo:

```bash
RUN="runs/campaign/COLOQUE_AQUI_O_RUN_ID_REAL"
printf 'Execucao: %s\n' "$RUN"
cat "$RUN/server-tools.json"
cat "$RUN/events-server.csv"
tail -n 35 "$RUN/intervention.log"
```

Estes comandos apenas leem os registros existentes, não iniciam Stress-NG. Confira a versão, parâmetros, horário de início/fim e código de retorno. Se a saída for longa, organize a janela do terminal ou faça duas capturas complementares da mesma execução. Use Win+Shift+S; salve PNG em `evidence/<RUN_ID>/stress-ng-terminal.png` (fora dos brutos). Registre o run_id, UTC, caminho e origem no índice. A imagem ilustra a intervenção, não substitui os dados brutos, o gráfico C12/C13 ou a Tabela 3. Priorize apêndice/material suplementar se o limite de páginas exigir. Não execute manualmente o estressor apenas para obter uma captura.

**Limites:** testes offline não comprovam o comportamento de systemd, sensores, rede, Stress-NG ou backends reais. A rampa não possui vigilância térmica contínua pelo supervisor; monitore-a presencialmente e aborte em caso de risco. Não iniciar a campanha definitiva antes dos gates físicos. O guia PDF será revisado a partir do código aprovado.
