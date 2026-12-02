#!/usr/bin/python3
"""Supervisor local das intervencoes C4-C7. Instalado como root, fora do clone.

A unidade transiente sobrevive a perda do SSH e tem prazo maximo. O worker
verifica recursos locais durante a intervencao; falhas de leitura abortam.
Nao altera metas, intensidade ou duracao experimental.
"""
import argparse
import fcntl
import glob
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

GIB = 1024 ** 3
UNIT = "tcc2-intervention"
ROOT = Path("/usr/local/sbin")
LOCK = "/run/lock/tcc2-intervention.lock"
SCRIPTS = {"cpu": 1, "mem": 2, "net": 1, "apifail": 0}


def mem_bytes(text):
    m = re.search(r"^MemAvailable:\s+(\d+)\s+kB$", text, re.M)
    if not m:
        raise ValueError("MemAvailable ausente")
    return int(m.group(1)) * 1024


def size_bytes(s):
    if not re.fullmatch(r"[1-9][0-9]{0,3}[MG]", s):
        raise ValueError("memoria: use inteiro positivo em M ou G")
    return int(s[:-1]) * (1024 ** (2 if s[-1] == "M" else 3))


def memory_limit(vm, cap, available):
    v, c = size_bytes(vm), size_bytes(cap)
    if not (0 < v < c <= 6 * GIB and 2 * c <= available and available - c >= 2 * GIB):
        raise ValueError("memoria: vm-bytes < MemoryMax <= 6 GiB, <= 50% do disponivel e reserva >= 2 GiB")


def limit_temp(value):
    n = float(value)
    if not math.isfinite(n) or not 0 < n <= 100:
        raise ValueError("TEMP_MAX_C deve ser definido (0 < valor <= 100), conforme hardware")
    return n


def validate(kind, duration, args):
    if kind not in SCRIPTS or len(args) != SCRIPTS[kind]:
        raise ValueError("intervencao ou quantidade de parametros invalida")
    if not re.fullmatch(r"[1-9][0-9]{0,2}", duration):
        raise ValueError("duracao invalida")
    dur = int(duration)
    if not 10 <= dur <= (300 if kind == "apifail" else 900):
        raise ValueError("duracao fora dos limites")
    if kind in ("cpu", "net"):
        if not re.fullmatch(r"[1-9][0-9]{0,3}", args[0]) or int(args[0]) > (100 if kind == "cpu" else 1000):
            raise ValueError("carga/atraso fora dos limites")
    if kind == "mem":
        size_bytes(args[0])
        size_bytes(args[1])
    return dur


def resources(temp_limit):
    avail = mem_bytes(Path("/proc/meminfo").read_text())
    disk = shutil.disk_usage("/").free
    # O limite considera o maior sensor hwmon, como no painel do servidor.
    temps = []
    for p in glob.glob("/sys/class/hwmon/hwmon*/temp*_input"):
        val = float(Path(p).read_text()) / 1000
        if math.isfinite(val) and -20 <= val <= 150:
            temps.append(val)
    if not temps:
        raise ValueError("temperatura indisponivel (hwmon)")
    if avail < 2 * GIB or disk < 20 * GIB or max(temps) >= temp_limit:
        raise ValueError(f"limite de seguranca: MemAvailable={avail/GIB:.2f} GiB; disco={disk/GIB:.2f} GiB; temp={max(temps):.1f} C")
    return avail


def cmd(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=10, check=True).stdout.strip()


def check_idle():
    for unit in ("tcc2-cpu", "tcc2-mem"):
        p = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=10)
        if p.stdout.strip() not in ("inactive", "unknown", "failed"):
            raise ValueError(f"estressor ativo ou estado desconhecido: {unit}")
    cid = cmd("docker", "ps", "-q", "--filter", "label=com.docker.compose.project=tcc2",
              "--filter", "label=com.docker.compose.service=nginx").splitlines()
    if len(cid) != 1:
        raise ValueError("NGINX tcc2 nao identificado de forma unica")
    pid = cmd("docker", "inspect", "-f", "{{.State.Pid}}", cid[0])
    if not pid.isdigit() or int(pid) <= 1:
        raise ValueError("PID do NGINX invalido")
    qdisc = cmd("nsenter", "-t", pid, "-n", "tc", "qdisc", "show", "dev", "eth0")
    if not qdisc or "netem" in qdisc:
        raise ValueError("qdisc indisponivel ou netem residual no NGINX")


def stop_nested(kind):
    if kind in ("cpu", "mem"):
        subprocess.run(["systemctl", "stop", f"tcc2-{kind}"], timeout=15, check=False,
                       stdout=subprocess.DEVNULL, stderr=sys.stderr)


def worker(kind, duration, args, temp):
    with open(LOCK, "a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_idle()
        avail = resources(temp)
        if kind == "mem":
            memory_limit(*args, avail)
        child = None
        failed = False
        def abort(signum, frame):
            raise InterruptedError(f"sinal {signum}")
        signal.signal(signal.SIGTERM, abort)
        signal.signal(signal.SIGINT, abort)
        signal.signal(signal.SIGHUP, abort)
        try:
            child = subprocess.Popen([str(ROOT / f"tcc2-{kind}.sh"), str(duration), *args])
            while child.poll() is None:
                resources(temp)
                time.sleep(2)
            if child.returncode:
                failed = True
        except (OSError, ValueError, InterruptedError, subprocess.SubprocessError) as exc:
            print(f"SEGURANCA: {exc}", file=sys.stderr)
            failed = True
        finally:
            if failed:
                stop_nested(kind)
            if child is not None and child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                    failed = True
        # A limpeza residual e obrigatoria, mesmo se o processo saiu com rc=0.
        check_idle()
        resources(temp)
        return 4 if failed else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("check", "run", "worker", "stop"))
    p.add_argument("temp")
    p.add_argument("kind", nargs="?")
    p.add_argument("duration", nargs="?")
    p.add_argument("args", nargs="*")
    a = p.parse_args(argv)
    try:
        if os.geteuid() != 0:
            raise ValueError("execute o supervisor instalado via sudo")
        temp = limit_temp(a.temp)
        if a.mode == "stop":
            if a.kind or a.duration or a.args:
                raise ValueError("stop aceita somente TEMP_MAX_C")
            pstop = subprocess.run(["systemctl", "stop", UNIT], timeout=35, capture_output=True, text=True)
            if pstop.returncode and "not loaded" not in pstop.stderr:
                raise ValueError(f"parada nao confirmada: {pstop.stderr.strip()}")
            check_idle()
            return 0
        if a.mode == "check":
            if a.kind or a.duration or a.args:
                raise ValueError("check aceita somente TEMP_MAX_C")
            with open(LOCK, "a", encoding="utf-8") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                check_idle()
                resources(temp)
            return 0
        dur = validate(a.kind, a.duration or "", a.args)
        if a.mode == "worker":
            if "/tcc2-intervention.service" not in Path("/proc/self/cgroup").read_text():
                raise ValueError("worker deve executar na unidade transiente")
            return worker(a.kind, dur, a.args, temp)
        return subprocess.run([
            "systemd-run", f"--unit={UNIT}", "--collect", "--wait", "--pipe", "--quiet",
            "-p", f"RuntimeMaxSec={dur + 45}s", "-p", "TimeoutStopSec=25s",
            "-p", "KillMode=mixed", str(ROOT / "tcc2-guard.py"), "worker",
            str(temp), a.kind, str(dur), *a.args,
        ]).returncode
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        print(f"SEGURANCA: {exc}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
