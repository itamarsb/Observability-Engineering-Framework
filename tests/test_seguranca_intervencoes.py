"""Testes offline do supervisor: nenhuma intervencao real, sudo ou Docker."""
import importlib.util
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("guard", ROOT / "experiments/stress-ng/tcc2-guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class SegurancaIntervencoes(unittest.TestCase):
    def test_teto_memoria(self):
        guard.memory_limit("4G", "5G", 12 * guard.GIB)
        for vm, cap, free in (("6G", "7G", 16), ("4G", "5G", 9),
                              ("5G", "5G", 16), ("1G", "2G", 3),
                              ("0G", "5G", 16)):
            with self.subTest(vm=vm, cap=cap, free=free), self.assertRaises(ValueError):
                guard.memory_limit(vm, cap, free * guard.GIB)

    def test_parametros_invalidos(self):
        self.assertEqual(guard.validate("cpu", "180", ["90"]), 180)
        self.assertEqual(guard.validate("net", "180", ["100"]), 180)
        for kind, dur, args in (("cpu", "180", ["101"]), ("net", "901", ["100"]),
                                ("net", "180", ["1001"]), ("apifail", "301", []),
                                ("mem", "180", ["4G"]), ("foo", "180", [])):
            with self.subTest(kind=kind, dur=dur, args=args), self.assertRaises(ValueError):
                guard.validate(kind, dur, args)

    def test_temperatura_obrigatoria(self):
        self.assertEqual(guard.limit_temp("75"), 75)
        for value in ("", "NaN", "inf", "0", "101"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                guard.limit_temp(value)

    def test_meminfo(self):
        self.assertEqual(guard.mem_bytes("MemAvailable: 2097152 kB\n"), 2 * guard.GIB)
        with self.assertRaises(ValueError):
            guard.mem_bytes("MemFree: 100 kB\n")

    def test_limites_recursos_e_sensor_ausente(self):
        for mem, disk, temps, ok in ((12, 50, ["50000"], True),
                                     (1, 50, ["50000"], False),
                                     (12, 19, ["50000"], False),
                                     (12, 50, ["75000"], False),
                                     (12, 50, [], False)):
            def read(p):
                if str(p) == "/proc/meminfo":
                    return f"MemAvailable: {mem * 1024 * 1024} kB\n"
                return temps[int(str(p)[-1])]
            with self.subTest(mem=mem, disk=disk, temps=temps), \
                    patch.object(guard.Path, "read_text", read), \
                    patch.object(guard.shutil, "disk_usage", return_value=SimpleNamespace(free=disk * guard.GIB)), \
                    patch.object(guard.glob, "glob", return_value=[f"/sensor{i}" for i in range(len(temps))]):
                if ok:
                    self.assertEqual(guard.resources(75), mem * guard.GIB)
                else:
                    with self.assertRaises(ValueError):
                        guard.resources(75)

    def test_netem_residual_bloqueia(self):
        with patch.object(guard.subprocess, "run", return_value=SimpleNamespace(stdout="inactive\n")), \
                patch.object(guard, "cmd", side_effect=["abc", "123", "qdisc netem 8001: root"]):
            with self.assertRaisesRegex(ValueError, "netem"):
                guard.check_idle()

    def test_estressor_ativo_bloqueia(self):
        with patch.object(guard.subprocess, "run", return_value=SimpleNamespace(stdout="active\n")):
            with self.assertRaisesRegex(ValueError, "estressor"):
                guard.check_idle()

    def test_sintaxe_shell(self):
        for p in [*sorted((ROOT / "experiments/stress-ng").glob("*.sh")),
                  ROOT / "scripts/run_scenario.sh", ROOT / "scripts/install_server_scripts.sh"]:
            with self.subTest(path=p.name):
                r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
