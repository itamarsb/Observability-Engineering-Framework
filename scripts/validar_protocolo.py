#!/usr/bin/env python3
"""Valida e sela os arquivos do protocolo v1 antes da campanha (sem executar carga)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import protocolo as pr

DIR = Path("experiments/scenarios")
LOCK = "protocol-v1.lock.json"
SCENARIOS = ("C0", "C2", "C3", "C4", "C5", "C6", "C7")
FILES = ("common.env", "campaign.env", "slo.env", "validade.env",
         "protocol-v1.md", *(f"{s}.env" for s in SCENARIOS))
BLOCKS = ("C0 C2 C3 C4 C5 C6", "C2 C4 C6 C3 C0 C5", "C5 C3 C6 C0 C2 C4")
FIELDS = ("Aplicacao", "Telemetria", "Gerador", "Capacidade (rampa)", "Demandas",
          "Janelas", "Perturbacoes", "Sonda", "Analise", "Validade", "Metas (SLO)",
          "Ordem", "Seguranca")


def number(env, key, lo, hi, integer=False):
    try:
        n = float(env[key])
    except (ValueError, KeyError, TypeError):
        raise ValueError(f"{key}: ausente ou invalido") from None
    if not math.isfinite(n) or not lo <= n <= hi or (integer and not n.is_integer()):
        raise ValueError(f"{key}: fora dos limites")
    return n


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read_protocol(directory):
    p = directory / "protocol-v1.md"
    content = p.read_text(encoding="utf-8")
    require("____" not in content, "protocol-v1.md contem campos em branco")
    require("CONGELADO em" in content.splitlines()[0], "registre data de congelamento no titulo")
    fields = {}
    for field in FIELDS:
        matches = [line.split("|")[2].strip() for line in content.splitlines()
                   if line.startswith("|") and len(line.split("|")) >= 4
                   and line.split("|")[1].strip() == field]
        require(len(matches) == 1 and bool(matches[0]), f"linha {field} ausente ou duplicada")
        fields[field] = matches[0]
    return fields


def memory(value):
    require(bool(re.fullmatch(r"[1-9][0-9]{0,3}[MG]", value)), "C5: memoria invalida")
    return int(value[:-1]) * (1024 if value[-1] == "G" else 1)


def escopo_reduzido(directory=DIR):
    texto = (Path(directory) / "protocol-v1.md").read_text(encoding="utf-8")
    return "Filtro de execucao: --cenarios C0,C2,C3,C6." in texto.splitlines()


def validate(directory=DIR):
    directory = Path(directory)
    for name in FILES:
        require((directory / name).is_file(), f"arquivo ausente: {name}")
    common, camp, slo, val = [pr.ler_env(directory / name) for name in FILES[:4]]
    require(common.get("PROTOCOL_VERSION") == "v1", "PROTOCOL_VERSION deve ser v1 (nao rascunho)")
    fields = read_protocol(directory)
    for key, expected in {"N": 20000, "WARMUP_S": 60, "PHASE_S": 180,
                          "PROBE_INTERVAL_S": 5, "PROBE_TIMEOUT_S": 2}.items():
        number(common, key, expected, expected, integer=True)
    require(common.get("HTTP_TIMEOUT") == "2s", "HTTP_TIMEOUT diverge do protocolo")
    require(common.get("COMPOSE_PROJECT") == "tcc2", "COMPOSE_PROJECT deve ser tcc2")
    require(bool(re.fullmatch(r"[0-9a-f]{64}", common.get("EXPECTED_DIGEST", ""))), "digest invalido")
    pre = number(common, "PRE_VUS", 1, 100000, True)
    number(common, "MAX_VUS", pre, 100000, True)
    number(common, "MAX_CLOCK_OFFSET_S", 0, 1)
    for key in ("SERVER", "SERVER_REPO", "BASE_URL", "RUNS_DIR"):
        require(bool(common.get(key)), f"{key} ausente")
    for i, block in enumerate(BLOCKS, 1):
        require(camp.get(f"BLOCO_{i}") == block, f"BLOCO_{i} diverge da matriz")
    require(camp.get("INCLUIR_C7") in ("true", "false"), "INCLUIR_C7 invalido")
    if escopo_reduzido(directory):
        require(camp["INCLUIR_C7"] == "false", "C7 fora do escopo reduzido")
        for i, ordem in enumerate(("C0 C2 C3 C6", "C2 C6 C3 C0", "C3 C6 C0 C2"), 1):
            require(f"- Bloco {i}: {ordem}." in (directory / "protocol-v1.md").read_text().splitlines(),
                    f"Ordem efetiva divergente no bloco {i}")
    number(camp, "INTERVALO_S", 120, 86400)
    number(camp, "ESTAVEL_S", 60, 86400)
    number(camp, "ESTAVEL_TENTATIVAS", 1, 100, True)
    number(camp, "REFAZER_FALHAS", 0, 10, True)
    number(camp, "CPU_REPOUSO_MAX_PCT", 0, 100)
    number(camp, "MEM_DISPONIVEL_MIN_GIB", 2, 100000)
    number(camp, "DISCO_LIVRE_MIN_GIB", 20, 100000)
    temp = number(camp, "TEMP_MAX_C", 0.01, 100)
    match = re.search(r"temperatura\s*<\s*(\d+(?:\.\d+)?)\s*C", fields["Seguranca"])
    require(match and float(match[1]) == temp, "TEMP_MAX_C diverge da linha Seguranca")
    p95 = number(slo, "SLO_P95_MS", 0, 100000)
    require(p95 > 0, "SLO P95 deve ser positivo")
    p99 = number(slo, "SLO_P99_MS", p95, 100000)
    erro = number(slo, "SLO_ERRO_MAX_PCT", 0, 100)
    disp = number(slo, "SLO_SONDA_MIN_PCT", 0, 100)
    fracao = number(slo, "SLO_VAZAO_MIN_FRACAO", 0, math.inf)
    require(fracao > 0, "SLO de vazao deve ser positivo")
    for pattern, value in (
        (r"P95\s*<=\s*(\d+(?:\.\d+)?)\s*ms", p95),
        (r"P99\s*<=\s*(\d+(?:\.\d+)?)\s*ms", p99),
        (r"erro\s*<=\s*(\d+(?:\.\d+)?)\s*%", erro),
        (r"disponibilidade\s*>=\s*(\d+(?:\.\d+)?)\s*%", disp),
        (r"vazao/oferta\s*>=\s*(\d+(?:\.\d+)?)\s*\(fracao\)", fracao),
    ):
        match = re.search(pattern, fields["Metas (SLO)"])
        require(match and float(match[1]) == value, f"SLO diverge do protocolo: {pattern}")
    ids = re.findall(r"C0-r0[123]-\d{8}T\d{6}Z", fields["Metas (SLO)"])
    require(len(ids) == 3 and {i.split("-")[1] for i in ids} == {"r01","r02","r03"},
            "registre os tres run_id da calibracao")
    number(slo, "SLO_COBERTURA_PCT", 100, 100)
    require(slo.get("SLO_FASE_CARGA") == "util" and slo.get("SLO_FASE_PERTURBACAO") == "durante",
            "fases de SLO divergentes")
    for key, expected in {"VAL_COBERTURA_SONDA_MIN_PCT":100, "VAL_DROPPED_MAX":0,
                          "VAL_CPU_GERADOR_MAX_PCT":85, "VAL_REINICIOS_MAX":0}.items():
        number(val, key, expected, expected)
    envs = {s: pr.ler_env(directory / f"{s}.env") for s in SCENARIOS}
    rates = {s: number(e, "RATE", 1, 1000000, True) for s,e in envs.items()}
    require(rates["C0"] < rates["C2"] < rates["C3"], "taxas C0/C2/C3 nao crescentes")
    for s in SCENARIOS:
        e = envs[s]
        kind = {"C4":"cpu","C5":"mem","C6":"net","C7":"apifail"}.get(s,"none")
        require(e.get("INTERVENTION") == kind, f"{s}: intervencao divergente")
        args = e.get("INTERVENTION_ARGS", "").split()
        if s in ("C0","C2","C3"):
            require(not args, f"{s}: argumentos indevidos")
            match = re.search(rf"{s}\s*=\s*(?:R0\s*=\s*)?(\d+)\s*RPS", fields["Demandas"])
            require(match and float(match[1]) == rates[s], f"{s}: RATE diverge de Demandas")
        else:
            require(rates[s] == rates["C0"], f"{s}: RATE deve ser R0")
            dur = 60 if s == "C7" else 180
            number({"d":e.get("INTERVENTION_DURATION_S", "180")}, "d", dur, dur, True)
            if s in ("C4","C6"):
                require(len(args)==1, f"{s}: argumento ausente")
                number({"x":args[0]},"x",1,100 if s=="C4" else 1000,True)
                pattern = r"--cpu-load\s+(\d+)" if s=="C4" else r"netem delay\s+(\d+)\s*ms"
                match = re.search(pattern, fields["Perturbacoes"])
                require(match and int(match[1]) == int(args[0]), f"{s}: intensidade diverge do protocolo")
            elif s == "C5":
                require(len(args)==2, "C5: argumentos ausentes")
                require(memory(args[0]) < memory(args[1]) <= 6144, "C5: teto de memoria invalido")
                match = re.search(r"--vm-bytes\s+(\d+[MG])\s+MemoryMax\s+(\d+[MG])", fields["Perturbacoes"])
                require(match and list(match.groups()) == args, "C5: memoria diverge do protocolo")
            else:
                require(not args, "C7: argumentos indevidos")
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in FILES}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--diretorio", type=Path, default=DIR)
    ap.add_argument("--selar", action="store_true", help="cria selo apos conferencia do operador; nao sobrescreve")
    a = ap.parse_args(argv)
    try:
        hashes = validate(a.diretorio)
        lock = a.diretorio / LOCK
        expected = {"version":"v1","sha256":hashes}
        if a.selar:
            with lock.open("x", encoding="utf-8") as f:
                json.dump(expected, f, indent=2, sort_keys=True)
                f.write("\n")
        else:
            require(json.loads(lock.read_text(encoding="utf-8")) == expected,
                    "selo divergente: parametros alterados apos congelamento")
        print("Protocolo v1 validado e selado.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"PROTOCOLO RECUSADO: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
