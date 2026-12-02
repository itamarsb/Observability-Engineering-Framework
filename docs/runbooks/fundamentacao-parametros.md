# Fundamentação e registro de parâmetros experimentais

As referências abaixo sustentam os métodos e mecanismos. Os valores numéricos específicos do laboratório não devem ser atribuídos a uma fonte que não os prescreva. Este registro é anterior à campanha definitiva; completar a decisão e a evidência de cada parâmetro durante os pilotos, antes de selar o protocolo.

| Referência primária | Aplicação no TCC2 | Limite da fundamentação |
|:---:|:---:|:---:|
| BEYER et al. (org.). Site Reliability Engineering. O'Reilly, 2016. [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) e [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) | SLIs, SLOs, percentis, latência, tráfego, erros e saturação | Não prescreve 2 × mediana, múltiplos de 25 ms, 1% de erro ou 99% de disponibilidade para este laboratório |
| BEYER et al. (org.). The Site Reliability Workbook. O'Reilly, 2018. [Implementing SLOs](https://sre.google/workbook/implementing-slos/) | Definição operacional dos indicadores e metas | Meta experimental não equivale a SLA de produção; valores locais devem ser justificados |
| ROSENTHAL, Casey et al. Chaos Engineering. O'Reilly, 2017. [Livro](https://www.oreilly.com/library/view/chaos-engineering/9781491988459/) | Hipótese de estado estável e minimização do raio de impacto | Não prescreve parâmetros numéricos do laboratório |
| AWS. [Test resiliency using chaos engineering](https://docs.aws.amazon.com/wellarchitected/2025-02-25/framework/rel_testing_resiliency_failure_injection_resiliency.html); [Stop conditions for AWS FIS](https://docs.aws.amazon.com/fis/latest/userguide/stop-conditions.html) | Estado estável, condições de parada, logs e rollback | Não fixa intensidade, duração ou limites térmicos |
| Grafana Labs. [Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/); [Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/); [Arrival-rate VU allocation](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/arrival-rate-vu-allocation/) | Carga oferecida independente da resposta; controle do gerador | Não prescreve 22,5%, 45%, 75%, 95% de vazão ou CPU do gerador de 85% |
| NIST/SEMATECH. [e-Handbook of Statistical Methods: Choosing an experimental design](https://itl.nist.gov/div898/handbook/pri/section3/pri3.htm) | Comparação controlada, repetições e blocos | Três repetições são escolha pragmática; não garantem potência estatística |
| Linux Kernel. [The /proc Filesystem](https://www.kernel.org/doc/html/v6.12/filesystems/proc.html); systemd. [Resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html) | MemAvailable, MemoryMax e MemorySwapMax | 2 GiB, 6 GiB, 50% e 20 GiB são margens operacionais locais, não padrões universais |
| Intel. [Core i7-2600 specifications](https://www.intel.com/content/www/us/en/products/sku/52213/intel-core-i72600-processor-8m-cache-up-to-3-80-ghz/specifications.html); Linux Kernel. [coretemp](https://docs.kernel.org/hwmon/coretemp.html), [hwmon sysfs](https://docs.kernel.org/hwmon/sysfs-interface.html) | Identificar sensor, grandeza térmica e limite crítico; escolher margem conservadora | Tcase não equivale à temperatura de junção dos núcleos; não copiar diretamente Tcase para TEMP_MAX_C |

## Decisões a registrar antes da campanha

- Capacidade: identificar rampa real, joelho, taxa estável e ausência de saturação do gerador; registrar os IDs e arquivos de análise.
- SLOs: identificar três pilotos C0 válidos e compatíveis. A regra de 2 × mediana, arredondada ao múltiplo superior de 25 ms, se trata de uma heurística comparativa definida previamente, não um padrão Google.
- Disponibilidade: com 36 oportunidades em 180 s, uma falha reduz a disponibilidade amostrada a 35/36 = 97,22%. A meta de 99% exige sucesso em todas as oportunidades nessa janela. Não extrapolar para disponibilidade mensal/anual.
- C4–C6: registrar intensidades dos pilotos e os indícios observados; não selecionar com base nos resultados definitivos.
- Segurança: registrar sensores identificados, temperatura em repouso e durante piloto, limite crítico pertinente, margem e justificativa de TEMP_MAX_C. Confirmar reservas de memória/disco e condições de parada. Não desabilitar sensores ou proteções.
- Janelas, cobertura, repetições e critérios restantes: registrar justificativa local, incluindo limitação amostral; não alegar prescrição numérica pelas referências.
- Registrar data, responsável e caminhos das evidências no diário de bordo e no protocolo. Não versionar segredos nem dados privados.
