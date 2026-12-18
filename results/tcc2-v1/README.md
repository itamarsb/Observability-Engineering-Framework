# Material complementar do TCC de Engenharia de Computação

**Desenvolvimento de framework de observabilidade utilizando tecnologias open source**  
Itamar de Sá Britto Júnior · UNINTER · 18 de dezembro de 2026

A campanha teve três blocos com uma execução de cada cenário por bloco. As 12 execuções foram válidas. Apenas C0-r01 atendeu aos cinco objetivos simultaneamente. Os pilotos C4 e C5 ficaram fora da campanha. O identificador da aplicação é `ae90e5b` e o da revisão experimental é `88366913d5e4260a239be4a4dac538e4b8223993`. A revisão experimental antecede a incorporação destes resultados.

## Como conferir a versão citada no artigo

O identificador `8836691` corresponde ao commit da bancada. A [publicação do protocolo no GitHub](https://github.com/itamarsb/Observability-Engineering-Framework/commit/212f58cb34cd83dec4b10f08522c5812adf95590) recebeu o identificador `212f58c`. Os dois commits têm a mesma árvore Git, `1ea5d9ee226d3a69521c17aef58d1080aca6d144`. O [protocolo em português](../../experiments/scenarios/protocol-v1.md) registra a ordem efetiva dos blocos na seção final. O [manifesto](../../experiments/scenarios/protocol-v1.lock.json) identifica os 12 arquivos selados.

## Guia de leitura

| Local no artigo | Material para conferência |
|---|---|
| Figura 1 · arquitetura | [Diagrama da bancada](../../docs/architecture/campanha-v1.svg) e [fluxos detalhados](../../docs/architecture/) |
| Seção 3.4 · calibração | [Degraus](C10-rampa-degraus.csv) e [gráfico da rampa](C10-rampa.png) |
| Tabela 1 · desenho da campanha | [Ordem e horários das execuções](tabelas/apendiceA2-auditoria.csv) |
| Seção 4.1 · 114 pares de logs e traces | [Auditoria de correlação](evidence-audit.json) |
| Tabela 2 e Figura 2 · carga | [Dados](tabelas/tabela2-carga.csv) e [gráfico](fig03-carga.png) |
| Tabela 3 · antes, durante e depois | [Repetições e fases](summary-runs.csv) e [síntese da intervenção](tabelas/tabela3-perturbacoes.csv) |
| Figura 3 · rede | [Execução C6-r02](C14-rede.png), selecionada pelo aumento mediano de P95 de 188,413 ms |
| Quadro 3 · objetivos de serviço | [Conformidade por indicador](tabelas/quadro3-sli-slo.csv) |

## Apêndices

- [A.1 — Execuções](tabelas/apendiceA1-execucoes.csv). Indicadores da fase útil de C0, C2 e C3 e da fase durante a intervenção de C6.
- [A.2 — Auditoria](tabelas/apendiceA2-auditoria.csv). Identificadores, horários, contagens, estado e hashes dos manifestos de integridade.
- [A.3 — SLIs e SLOs](tabelas/apendiceA3-sli-slo.csv). Avaliação por repetição na fase útil de C0, C2 e C3 e durante a intervenção em C6.

## Como conferir os dados

O [resumo por execução](summary-runs.csv) contém 30 linhas, incluindo os aquecimentos. O [resumo por cenário](summary-scenarios.csv) agrega seis combinações de cenário e fase. A Tabela 3 do artigo detalha as três repetições de C6. Para reproduzi-la, filtre C6 por repetição e fase e consulte os campos `p95_ms`, `delta_p95_ms` e `recuperacao_s`. O tempo de recuperação identifica o início da primeira janela que satisfez o critério sustentado.

No Apêndice A.3 a vazão é arredondada para exibição. Consulte a coluna `vazao_sucesso_rps` do resumo por execução para comparar com a oferta. Em C6, durante a intervenção, os valores de 3,994, 3,999 e 3,994 RPS ficam abaixo de 4 RPS. Uma execução pode ser tecnicamente válida mesmo que descumpra uma meta.

Os hashes em [SHA256SUMS](SHA256SUMS) permitem verificar os arquivos desta seleção com `sha256sum -c SHA256SUMS` a partir desta pasta. Os dados são consolidados. Os registros brutos da bancada e os arquivos de configuração privados não fazem parte deste pacote. A análise da rampa usou uma cópia conferida com o manifesto original, sem a última linha de encerramento acrescentada ao log do orquestrador após a geração dos hashes. As medições foram preservadas.
