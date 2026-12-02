#!/usr/bin/env python3
"""Audita evidencias locais e correlaciona Loki/Tempo por trace_id, sem consultar a rede."""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from analyze_run import parse_ts

VERSION = "auditar_evidencias/1.0"
METRICS = ("cpu_host_pct", "mem_available_bytes", "rps_work", "p95_server_ms",
           "p99_server_ms", "up")


def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def normalize_trace(value):
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9a-fA-F]{1,32}", value):
        tid = value.lower().zfill(32)
    else:
        try:
            raw = base64.b64decode(value, validate=True)
        except (ValueError, TypeError):
            return None
        if len(raw) != 16:
            return None
        tid = raw.hex()
    return tid if tid != "0" * 32 else None


def log_attrs(entry):
    body = entry.get("line", "")
    attrs = {}
    if isinstance(body, str) and body.startswith("{"):
        try:
            obj = json.loads(body)
            if isinstance(obj, dict):
                attrs.update(obj)
        except ValueError:
            pass
    attrs.update(entry.get("fields") or {})
    attrs.update(entry.get("structured_metadata") or {})
    if body == "request_completed":
        attrs.setdefault("event", body)
    return attrs


def log_candidates(path, rid, start, end):
    """Somente /work da carga, nao a sonda nem outra execucao; janela do servidor."""
    candidates = {}
    total = 0
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            attrs = log_attrs(obj)
            ts = int(obj["ts_ns"]) / 1e9
            if not (start <= ts < end and attrs.get("run_id") == rid
                    and attrs.get("event") == "request_completed" and attrs.get("route") == "/work"):
                continue
            total += 1
            tid = normalize_trace(attrs.get("trace_id") or attrs.get("traceID") or attrs.get("traceid"))
            if tid:
                candidates.setdefault(tid, {"trace_id": tid, "ts_ns": obj["ts_ns"],
                                            "run_id": rid, "route": "/work",
                                            "status_code": attrs.get("status_code"),
                                            "duration_ms": attrs.get("duration_ms")})
    return total, candidates


def spans(trace):
    """Tempo v2: trace.batches ou resourceSpans; suporta JSON OTLP."""
    obj = trace.get("trace", trace)
    for resource in obj.get("batches", obj.get("resourceSpans", obj.get("resource_spans", []))):
        for scope in resource.get("scopeSpans", resource.get("scope_spans",
                             resource.get("instrumentationLibrarySpans", []))):
            yield from scope.get("spans", [])


def attributes(span):
    return {a["key"]: a.get("value", {}).get("stringValue", a.get("value", {}).get("string_value"))
            for a in span.get("attributes", []) if "key" in a}


def correlate(trace, tid, rid):
    ss = list(spans(trace))
    same = [s for s in ss if normalize_trace(s.get("traceId", s.get("trace_id", s.get("traceID")))) == tid]
    if not same:
        return None
    roots = [s for s in same if attributes(s).get("tcc2.run_id") == rid]
    if not roots:
        return None
    return {"span_names": sorted({str(s.get("name", "")) for s in same}),
            "matching_run_id": rid}


def metric_info(path, start, end):
    """Cobertura descritiva por serie; pontos de consulta nao equivalem a scrapes novos."""
    data = read_json(path)
    if data.get("status") != "success" or data.get("data", {}).get("resultType") != "matrix":
        raise ValueError(f"resposta Prometheus invalida: {path.name}")
    series = []
    for s in data["data"]["result"]:
        times = sorted({float(t) for t, v in s.get("values", [])
                        if start <= float(t) < end and math.isfinite(float(t)) and math.isfinite(float(v))})
        series.append({"labels": s.get("metric", {}), "samples": len(times),
                       "first_epoch": times[0] if times else None, "last_epoch": times[-1] if times else None,
                       "max_gap_s": round(max([b-a for a,b in zip(times,times[1:])] +
                                            ([times[0]-start,end-times[-1]] if times else [end-start])), 3)})
    return series


def audit(run):
    run = Path(run)
    m = read_json(run / "manifest.json")
    rid = m["run_id"]
    if rid != run.name:
        raise ValueError("run_id difere da pasta")
    synthetic = bool(m.get("synthetic")) or m.get("kind") == "synthetic" or rid.startswith("SINT")
    offset = float(m["clock_offset_s"])
    if not math.isfinite(offset):
        raise ValueError("clock_offset_s invalido")
    with (run / "analysis" / "phases.csv").open(encoding="utf-8", newline="") as f:
        phases = list(csv.DictReader(f))
    windows = [(r["fase"], parse_ts(r["inicio_utc"]) + offset, parse_ts(r["fim_utc"]) + offset)
               for r in phases if r["fase"] != "aquecimento"]
    if not windows or any(b <= a for _,a,b in windows):
        raise ValueError("fases ausentes ou invalidas")
    start, end = min(a for _,a,_ in windows), max(b for _,_,b in windows)
    server = run / "server"
    issues, metrics, matches, files = [], {}, [], []
    def record(p):
        files.append({"path": str(p.relative_to(run)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    for name in ("manifest.json", "analysis/phases.csv"):
        record(run / name)
    for metric in METRICS:
        p = server / f"prom-{metric}.json"
        if not p.is_file():
            issues.append(f"metrica ausente: {metric}")
            continue
        record(p)
        metrics[metric] = {phase: metric_info(p, a, b) for phase,a,b in windows}
        for phase, series in metrics[metric].items():
            if not any(s["samples"] for s in series):
                issues.append(f"metrica sem amostras: {metric}/{phase}")
    p = server / "loki-api.jsonl"
    total, candidates = 0, {}
    if p.is_file():
        record(p)
        total, candidates = log_candidates(p, rid, start, end)
    if not candidates:
        issues.append("sem log Loki /work com trace_id valido na janela util")
    for tid, log in sorted(candidates.items()):
        p = server / "traces" / f"{tid}.json"
        if not p.is_file():
            continue
        trace = correlate(read_json(p), tid, rid)
        if trace:
            record(p)
            matches.append({**log, **trace, "trace_file": str(p.relative_to(run))})
    if not matches:
        issues.append("nenhum par Loki/Tempo confirmado por trace_id e run_id")
    return {"script": VERSION, "run_id": rid, "dados_sinteticos": synthetic,
            "status": "PENDENCIA" if issues else "CORRELACAO_CONFIRMADA",
            "limites": "Amostras de consulta Prometheus nao provam completude dos scrapes; correlacao por trace_id somente entre log e trace.",
            "clock_offset_s": offset, "windows_server_epoch": windows, "metrics": metrics,
            "loki_request_completed": total, "loki_trace_ids": len(candidates),
            "pairs": matches, "issues": issues, "inputs": files}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("--saida", type=Path, help="padrao: analysis/evidence-audit.json")
    a = p.parse_args(argv)
    try:
        result = audit(a.run)
        dest = a.saida or a.run / "analysis/evidence-audit.json"
        # Nao sobrescrever fontes brutas por acidente.
        if dest.exists() and not dest.is_file():
            raise ValueError("destino invalido")
        if dest.resolve() != (a.run / "analysis/evidence-audit.json").resolve() and (
                dest.resolve() == a.run.resolve() or a.run.resolve() in dest.resolve().parents):
            raise ValueError("destino dentro da execucao deve ser analysis/evidence-audit.json")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{result['status']}: {result['run_id']}; pares={len(result['pairs'])}; {dest}")
        for issue in result["issues"]:
            print(f"AVISO: {issue}")
        return 2 if result["issues"] else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"EVIDENCIAS RECUSADAS: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
