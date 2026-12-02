#!/usr/bin/env python3
"""Confere scripts instalados no servidor, sem sudo e sem iniciar intervencao."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("tcc2-guard.py", "tcc2-cpu.sh", "tcc2-mem.sh", "tcc2-net.sh", "tcc2-apifail.sh")
INSTALLED = "/usr/local/sbin/"


def verify(server, source=ROOT / "experiments/stress-ng"):
    if not server or server.startswith("-"):
        raise ValueError("destino SSH invalido")
    local = {n: hashlib.sha256((source / n).read_bytes()).hexdigest() for n in NAMES}
    command = "sha256sum " + " ".join(INSTALLED+n for n in NAMES) + " && stress-ng --version"
    p = subprocess.run(["ssh", "-o", "BatchMode=yes", server, command],
                       capture_output=True, text=True, timeout=30, check=True)
    lines = p.stdout.splitlines()
    if len(lines) < len(NAMES)+1:
        raise ValueError("servidor nao informou hashes e versao")
    for n, line in zip(NAMES, lines):
        fields = line.split()
        if len(fields) != 2 or fields[1].lstrip("*") != INSTALLED+n or fields[0] != local[n]:
            raise ValueError(f"script instalado divergente: {n}; reinstale pelo runbook")
    version = "\n".join(lines[len(NAMES):]).strip()
    if not version.startswith("stress-ng"):
        raise ValueError("versao de stress-ng nao identificada")
    return {"scripts_sha256": local, "stress_ng_version": version}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("server")
    a = ap.parse_args()
    try:
        print(json.dumps(verify(a.server), indent=2))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"FERRAMENTAS RECUSADAS: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
