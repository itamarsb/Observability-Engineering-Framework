#!/usr/bin/env python3
"""Deriva P95/P99 de exatamente tres pilotos C0 validos e comparaveis.

Selecionar os run_id explicitamente (r01, r02, r03). A meta de cada percentil
e 2 x a mediana da fase util, arredondada para cima ao multiplo de 25 ms.
Sem --gravar, apenas imprime. Dados sinteticos nunca calibram metas reais.
A gravacao exige protocolo em rascunho e confirmacao do operador.

Uso: python3 scripts/derive_slo.py runs/pilot --pilotos ID1 ID2 ID3 [--gravar]
"""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation, ROUND_CEILING
import os
from pathlib import Path
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocolo as pr  # noqa: E402
from run_context import ler_csv, ler_json, ler_texto  # noqa: E402
from analyze_run import SONDA_METODO  # noqa: E402
from revisar_execucoes import conferir_checksums  # noqa: E402

RUN_ID = re.compile(r"C0-(r0[123])-\d{8}T\d{6}Z")
CLASSIFICACAO = re.compile(r"^\s*-\s*Classificacao final:\s*(\S+)\s*$", re.M)
# Configuracao efetivamente registrada pelo orquestrador (run_scenario.sh).
COMPATIVEIS = (
    "commit", "protocol_version", "base_url", "n", "expected_digest",
    "rate_rps", "warmup_s", "phase_s", "total_s", "http_timeout",
    "pre_vus", "max_vus", "probe_interval_s", "probe_timeout_s",
    "intervention", "intervention_args", "intervention_duration_s",
    "compose_project", "generator",
)


def numero(v, campo, *, positivo=False):
    try:
        n = Decimal(str(v))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{campo}: valor numerico ausente ou invalido") from None
    if not n.is_finite() or n < 0 or (positivo and n == 0):
        raise ValueError(f"{campo}: valor fora do dominio")
    return n


def ler_piloto(base: Path, rid: str):
    match = RUN_ID.fullmatch(rid)
    if not match:
        raise ValueError(f"{rid}: informe o run_id completo de um piloto C0")
    pasta = base / rid
    if not pasta.is_dir() or pasta.is_symlink():
        raise ValueError(f"{rid}: pasta de piloto inexistente ou link simbolico")
    m = ler_json(pasta / "manifest.json")
    if (m.get("run_id") != rid or m.get("scenario") != "C0"
            or m.get("repetition") != match.group(1) or m.get("kind") != "pilot"
            or m.get("synthetic") or m.get("protocol_version") == "SINTETICO"):
        raise ValueError(f"{rid}: manifesto nao identifica um piloto C0 real")
    if m.get("intervention") != "none" or m.get("k6_exit_code") != 0:
        raise ValueError(f"{rid}: intervencao indevida ou falha do k6")
    if m.get("intervention_args") != "":
        raise ValueError(f"{rid}: parametros de intervencao incompativeis com C0")
    notas = ler_texto(pasta / "notes.md")
    if CLASSIFICACAO.findall(notas) != ["VALIDA"] or "INVALIDA:" in notas:
        raise ValueError(f"{rid}: piloto sem classificacao final VALIDA inequivoca")
    checks = ler_texto(pasta / "checksums.sha256")
    if not any(line.split(None, 1)[-1].strip().lstrip("*").removeprefix("./") == "manifest.json"
               for line in checks.splitlines() if line.strip()):
        raise ValueError(f"{rid}: manifesto nao coberto pelos checksums")
    ok, msg = conferir_checksums(str(pasta))
    if not ok:
        raise ValueError(f"{rid}: integridade: {msg}")
    faltam = [k for k in COMPATIVEIS if k not in m or m[k] is None
              or (m[k] == "" and k != "intervention_args")]
    if faltam:
        raise ValueError(f"{rid}: campos ausentes: {', '.join(faltam)}")
    if not isinstance(m["generator"], dict) or not all(
            m["generator"].get(k) for k in ("host", "kernel", "k6", "python")):
        raise ValueError(f"{rid}: identificacao incompleta do gerador")
    for k in ("rate_rps", "n", "phase_s", "total_s", "pre_vus", "max_vus",
              "probe_interval_s", "probe_timeout_s"):
        numero(m[k], k, positivo=True)
    numero(m["warmup_s"], "warmup_s")
    # O orquestrador registra a duracao padrao mesmo quando nao ha intervencao.
    numero(m["intervention_duration_s"], "intervention_duration_s")
    if m["total_s"] != m["warmup_s"] + m["phase_s"]:
        raise ValueError(f"{rid}: duracao inconsistente")
    util = [r for r in ler_csv(pasta / "analysis" / "phases.csv") if r.get("fase") == "util"]
    if len(util) != 1:
        raise ValueError(f"{rid}: esperada exatamente uma linha da fase util")
    r = util[0]
    if r.get("run_id") != rid or r.get("cenario") != "C0" or r.get("repeticao") != match.group(1):
        raise ValueError(f"{rid}: identificacao da fase util divergente")
    numero(r.get("respostas_corretas"), "respostas_corretas", positivo=True)
    if numero(r.get("dropped_iterations"), "dropped_iterations") != 0:
        raise ValueError(f"{rid}: dropped_iterations deve ser zero para calibracao")
    prev = numero(r.get("sondas_previstas"), "sondas_previstas", positivo=True)
    exe = numero(r.get("sondas_executadas"), "sondas_executadas")
    if r.get("sonda_metodo") != SONDA_METODO or exe != prev:
        raise ValueError(f"{rid}: cobertura temporal da sonda incompleta ou analise antiga")
    p95 = numero(r.get("p95_ms"), "P95")
    p99 = numero(r.get("p99_ms"), "P99")
    if p99 < p95 or p95 == 0:
        raise ValueError(f"{rid}: percentis inconsistentes")
    return m, p95, p99


def derivar(base: Path, ids: list[str]):
    if len(ids) != 3 or len(set(ids)) != 3:
        raise ValueError("selecione exatamente tres run_id distintos")
    pilotos = [ler_piloto(base, rid) for rid in ids]
    if {m["repetition"] for m, _, _ in pilotos} != {"r01", "r02", "r03"}:
        raise ValueError("selecione uma execucao de cada repeticao r01, r02 e r03")
    ref = pilotos[0][0]
    for m, _, _ in pilotos[1:]:
        dif = [k for k in COMPATIVEIS if m[k] != ref[k]]
        if dif:
            raise ValueError(f"{m['run_id']}: parametros divergentes: {', '.join(dif)}")
    med95 = statistics.median([p95 for _, p95, _ in pilotos])
    med99 = statistics.median([p99 for _, _, p99 in pilotos])
    def arredondar(v):
        return int((2 * v / 25).to_integral_value(rounding=ROUND_CEILING) * 25)
    return pilotos, med95, med99, arredondar(med95), arredondar(med99)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pasta", nargs="?", default="runs/pilot")
    ap.add_argument("--pilotos", nargs=3, required=True, metavar=("R01", "R02", "R03"))
    ap.add_argument("--gravar", action="store_true", help="grava metas e run_id no protocolo")
    ap.add_argument("--sim", action="store_true", help="confirma a gravacao sem perguntar")
    ap.add_argument("--slo", default=os.path.join(pr.CENARIOS_DIR, "slo.env"))
    ap.add_argument("--protocolo", default=pr.PROTOCOLO)
    ap.add_argument("--common", default=pr.COMMON)
    a = ap.parse_args()
    try:
        pilotos, med95, med99, m95, m99 = derivar(Path(a.pasta), a.pilotos)
        for m, p95, p99 in pilotos:
            print(f"  {m['run_id']}: P95={p95} ms P99={p99} ms")
        print(f"\nmediana P95={med95} ms; mediana P99={med99} ms")
        print(f"SLO_P95_MS={m95}\nSLO_P99_MS={m99}")
        if not a.gravar:
            print("Nada foi gravado. Revise os pilotos antes de repetir com --gravar.")
            return 0
        versao = pr.ler_env(a.common).get("PROTOCOL_VERSION", "")
        if not versao.endswith("-rascunho") or any(
                m["protocol_version"] != versao for m, _, _ in pilotos):
            print("RECUSADO: protocolo ausente, congelado ou divergente dos pilotos.", file=sys.stderr)
            return 3
        atual = pr.linha_protocolo(a.protocolo, "Metas (SLO)")
        if not atual or "regra:" not in atual or not os.path.isfile(a.slo):
            raise ValueError("slo.env ou linha Metas (SLO) do protocolo ausente/incompleta")
        if Path(a.slo).resolve() == Path(a.protocolo).resolve():
            raise ValueError("arquivos de destino devem ser distintos")
        resto = atual.split("regra:", 1)[1]
        ids = ", ".join(m["run_id"] for m, _, _ in pilotos)
        linha = (f"P95 <= {m95} ms; P99 <= {m99} ms (medianas dos 3 pilotos C0: "
                 f"P95 {med95} ms e P99 {med99} ms; run_id: {ids}; regra:{resto}")
        if not pr.confirmar(f"Gravar P95 <= {m95} ms e P99 <= {m99} ms?", a.sim):
            print("Nada foi gravado.")
            return 0
        pr.gravar_env(a.slo, "SLO_P95_MS", str(m95))
        pr.gravar_env(a.slo, "SLO_P99_MS", str(m99))
        pr.definir_linha_protocolo(a.protocolo, "Metas (SLO)", linha)
        print(f"Gravado: {a.slo} e Metas (SLO) de {a.protocolo}")
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        print(f"RECUSADO: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
