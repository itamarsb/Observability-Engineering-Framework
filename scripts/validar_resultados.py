"""Preflight da geracao: campanha completa, sem misturar dados, antes de publicar."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import protocolo as pr
import validar_protocolo as vp
from analyze_run import SONDA_METODO
from auditar_evidencias import audit
from run_context import ler_csv, ler_json, ler_texto
from revisar_execucoes import conferir_checksums

SCENARIOS = ("C0", "C2", "C3", "C4", "C5", "C6")
REPS = ("r01", "r02", "r03")
CLASS = re.compile(r"(?im)^\s*-\s*Classificacao final:\s*(VALIDA|INVALIDA|PENDENTE)\s*$")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def synthetic(m):
    return (bool(m.get("synthetic")) or m.get("kind") == "synthetic"
            or str(m.get("run_id", "")).startswith("SINT")
            or m.get("protocol_version") == "SINTETICO")


def numeric(v, field, rid):
    try:
        n = float(v)
    except (ValueError, TypeError):
        raise ValueError(f"{rid}: {field} ausente ou invalido") from None
    require(math.isfinite(n), f"{rid}: {field} nao finito")
    return n


def integrity(path, required):
    checks = path / "checksums.sha256"
    entries = {}
    for line in ler_texto(checks).splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        name = name.strip().lstrip("*").removeprefix("./")
        require(bool(re.fullmatch(r"[0-9a-f]{64}", digest)), f"{path.name}: checksum invalido")
        require(name not in entries and Path(name).is_relative_to(".")
                and ".." not in Path(name).parts, f"{path.name}: caminho de checksum invalido")
        entries[name] = digest
    require(set(required) <= entries.keys(), f"{path.name}: checksums sem arquivos brutos obrigatorios")
    ok, msg = conferir_checksums(str(path))
    require(ok, f"{path.name}: integridade: {msg}")


def verify_derivatives(path):
    """Recalcula a analise a partir dos brutos sem alterar os originais."""
    with tempfile.TemporaryDirectory(prefix="tcc2-reanalise-") as tmp:
        out = Path(tmp) / "analysis"
        p = subprocess.run([sys.executable, str(Path(__file__).with_name("analyze_run.py")),
                            str(path), "--output-dir", str(out)], capture_output=True, text=True)
        require(p.returncode == 0, f"{path.name}: reanalise falhou: {p.stderr[-500:]}")
        for name in ("phases.csv", "windows.csv", "summary.json"):
            require((path / "analysis" / name).read_bytes() == (out / name).read_bytes(),
                    f"{path.name}: derivado divergente dos brutos: {name}; revise/reanalise")


def check_phases(path, m):
    rid = m["run_id"]
    phases = ler_csv(path / "analysis" / "phases.csv")
    names = ["aquecimento", "util"] if m["scenario"] in SCENARIOS[:3] else [
        "aquecimento", "antes", "durante", "depois"]
    require([r.get("fase") for r in phases] == names, f"{rid}: fases ausentes, duplicadas ou fora de ordem")
    for r in phases:
        require((r.get("run_id"), r.get("cenario"), r.get("repeticao")) ==
                (rid, m["scenario"], m["repetition"]), f"{rid}: identidade da fase divergente")
        require(numeric(r.get("duracao_s"), "duracao_s", rid) > 0, f"{rid}: fase sem duracao")
        if r["fase"] == "aquecimento":
            continue
        for k in ("p95_ms", "p99_ms", "erro_composto_pct", "vazao_sucesso_rps", "disponibilidade_pct"):
            n = numeric(r.get(k), k, rid)
            require(n >= 0 and (not k.endswith("_pct") or n <= 100), f"{rid}: {k} fora do dominio")
        require(float(r["p99_ms"]) >= float(r["p95_ms"]), f"{rid}: percentis invertidos")
        prev = numeric(r.get("sondas_previstas"), "sondas_previstas", rid)
        exe = numeric(r.get("sondas_executadas"), "sondas_executadas", rid)
        ok = numeric(r.get("sondas_corretas"), "sondas_corretas", rid)
        require(r.get("sonda_metodo") == SONDA_METODO and prev > 0 and prev == exe
                and 0 <= ok <= exe and all(x.is_integer() for x in (prev, exe, ok))
                and numeric(r.get("cobertura_pct"), "cobertura_pct", rid) == 100,
                f"{rid}: cobertura temporal incompleta ou antiga")
    summary = ler_json(path / "analysis" / "summary.json")
    require(summary.get("run_id") == rid, f"{rid}: identidade do resumo divergente")
    if len(names) == 4:
        delta = numeric(summary.get("delta_p95_ms"), "delta_p95_ms", rid)
        require(abs(delta - (float(phases[2]["p95_ms"]) - float(phases[1]["p95_ms"]))) <= .002,
                f"{rid}: Delta P95 diverge das fases")


def preflight(runs, ramp, slo_path, demo=False, directory=vp.DIR):
    runs, directory = Path(runs), Path(directory)
    require(runs.is_dir(), "pasta da campanha ausente")
    expected = SCENARIOS
    common = {}
    seal_hash = None
    if not demo:
        hashes = vp.validate(directory)
        lock = directory / vp.LOCK
        require(ler_json(lock) == {"version": "v1", "sha256": hashes}, "selo do protocolo divergente")
        seal_hash = hashlib.sha256(lock.read_bytes()).hexdigest()
        require(Path(slo_path).resolve() == (directory / "slo.env").resolve(),
                "metas devem vir do slo.env selado")
        common = pr.ler_env(directory / "common.env")
        camp = pr.ler_env(directory / "campaign.env")
        if vp.escopo_reduzido(directory):
            expected = ("C0", "C2", "C3", "C6")
        if camp["INCLUIR_C7"] == "true":
            expected += ("C7",)
        cap = vp.read_protocol(directory)["Capacidade (rampa)"]
        ids = re.findall(r"\bRAMP-\d{8}T\d{6}Z\b", cap)
        require(len(ids) == 1, "registre a rampa real utilizada na linha Capacidade (rampa)")
        ramp = Path(ramp) if ramp else runs.parent / "pilot" / ids[0]
        require(ramp.name == ids[0], "rampa diverge do protocolo selado")
    else:
        require(ramp is not None, "--sintetico exige --rampa explicita")
        ramp = Path(ramp)

    require(ramp.is_dir(), f"rampa ausente: {ramp}")
    rm = ler_json(ramp / "manifest.json")
    require(rm.get("scenario") == "RAMP" and rm.get("run_id") == ramp.name
            and synthetic(rm) == demo and rm.get("kind") == ("synthetic" if demo else "pilot"),
            "rampa de tipo ou identidade incorreta")
    integrity(ramp, ("manifest.json", "k6-raw.json"))
    if not demo:
        require("INVALIDA:" not in ler_texto(ramp / "notes.md"), "rampa invalidada")

    selected, commits = {}, set()
    expected_pairs = {(c, r) for c in expected for r in REPS}
    for path in sorted(p for p in runs.iterdir() if p.is_dir()):
        rid = path.name
        notes = ler_texto(path / "notes.md")
        states = CLASS.findall(notes)
        require(len(states) == 1 and states[0] != "PENDENTE", f"{rid}: classificacao pendente ou ambigua")
        mpath = path / "manifest.json"
        if not mpath.exists() and states[0] == "INVALIDA":
            continue  # tentativa abortada antes do manifesto: fica no diretorio
        m = ler_json(mpath)
        require(synthetic(m) == demo, f"{rid}: mistura de dados reais e sinteticos")
        require(m.get("run_id") == rid, f"{rid}: identidade do manifesto divergente")
        if states[0] == "INVALIDA":
            continue
        require("INVALIDA:" not in notes, f"{rid}: classificacao contradiz falha tecnica")
        pair = (m.get("scenario"), m.get("repetition"))
        require(pair in expected_pairs, f"{rid}: cenario/repeticao fora do protocolo")
        require(pair not in selected, f"{rid}: repeticao valida duplicada: {pair}")
        require(m.get("kind") == ("synthetic" if demo else "campaign") and m.get("k6_exit_code") == 0,
                f"{rid}: tipo de execucao ou k6 invalido")
        required = ["manifest.json", "k6-raw.json", "probe.csv"]
        if not demo:
            required += ["server-commit.txt", "server/export-report.json", "server-tools.json"]
            if pair[0] in ("C4", "C5"):
                required += ["intervention.log", "server/stress-units.log"]
            if pair[0] not in SCENARIOS[:3]:
                required += ["events-server.csv"]
        integrity(path, required)
        if not demo:
            tools = ler_json(path / "server-tools.json")
            require(str(tools.get("stress_ng_version", "")).startswith("stress-ng")
                    and set(tools.get("scripts_sha256", {})) ==
                    {"tcc2-guard.py", "tcc2-cpu.sh", "tcc2-mem.sh", "tcc2-net.sh", "tcc2-apifail.sh"}
                    and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in tools["scripts_sha256"].values()),
                    f"{rid}: registro de ferramentas do servidor incompleto")
            if pair[0] in ("C4", "C5"):
                require(all((path / f).stat().st_size > 0 for f in ("intervention.log", "server/stress-units.log")),
                        f"{rid}: registros da intervencao vazios")
            require(m.get("protocol_version") == "v1" and m.get("protocol_seal_sha256") == seal_hash
                    and m.get("git_clean") is True, f"{rid}: protocolo/commit nao selado ou arvore suja")
            commit = m.get("commit", "")
            require(bool(re.fullmatch(r"[0-9a-f]{40}", commit))
                    and ler_texto(path / "server-commit.txt").strip() == commit,
                    f"{rid}: commit do servidor diverge")
            commits.add(commit)
            report = ler_json(path / "server" / "export-report.json")
            require(report.get("run_id") == rid and bool(report.get("items")), f"{rid}: exportacao sem identidade ou itens")
            require(not any(isinstance(v, dict) and ("error" in v or v.get("rc") not in (None, 0))
                            for v in report["items"].values()), f"{rid}: exportacao com erro")
            env = pr.ler_env(directory / f"{pair[0]}.env")
            for mk, value in (("rate_rps", env["RATE"]), ("n", common["N"]),
                              ("warmup_s", common["WARMUP_S"]), ("phase_s", common["PHASE_S"]),
                              ("pre_vus", common["PRE_VUS"]), ("max_vus", common["MAX_VUS"]),
                              ("probe_interval_s", common["PROBE_INTERVAL_S"]),
                              ("probe_timeout_s", common["PROBE_TIMEOUT_S"])):
                require(numeric(m.get(mk), mk, rid) == float(value), f"{rid}: {mk} diverge do selo")
            for mk, value in (("base_url", common["BASE_URL"]), ("expected_digest", common["EXPECTED_DIGEST"]),
                              ("http_timeout", common["HTTP_TIMEOUT"]), ("compose_project", common["COMPOSE_PROJECT"]),
                              ("intervention", env["INTERVENTION"]), ("intervention_args", env.get("INTERVENTION_ARGS",""))):
                require(m.get(mk) == value, f"{rid}: {mk} diverge do selo")
            require(m["intervention"] == "none" or (m.get("intervention_rc") == 0 and
                    m.get("intervention_duration_s") == int(env.get("INTERVENTION_DURATION_S", common["PHASE_S"]))),
                    f"{rid}: intervencao divergente ou falhou")
        check_phases(path, m)
        verify_derivatives(path)
        if not demo:
            evidence = audit(path)
            require(bool(evidence["pairs"]), f"{rid}: correlacao Loki/Tempo nao confirmada; revise as evidencias")
            # Os arquivos usados na correlacao e nas metricas devem estar cobertos pelos hashes brutos.
            integrity(path, [f["path"] for f in evidence["inputs"] if not f["path"].startswith("analysis/")])
        selected[pair] = rid
    missing = sorted(expected_pairs - selected.keys())
    require(not missing, "faltam repeticoes validas: " + ", ".join(f"{c}/{r}" for c,r in missing))
    require(demo or len(commits) == 1, "campanha combina commits distintos")
    return ramp, selected, seal_hash
