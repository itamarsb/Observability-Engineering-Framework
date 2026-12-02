"""Integracao offline: nao usa SSH real, sudo, Docker ou stress-ng."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verificar_ferramentas as vf


class FerramentasServidor(unittest.TestCase):
    def test_scripts_instalados_e_versao(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for n in vf.NAMES:
                (p / n).write_text(n)
            hashes = {n: hashlib.sha256((p / n).read_bytes()).hexdigest() for n in vf.NAMES}
            output = "\n".join(f"{hashes[n]}  /usr/local/sbin/{n}" for n in vf.NAMES)
            output += "\nstress-ng, version OFFLINE\n"
            with patch.object(vf.subprocess, "run", return_value=SimpleNamespace(stdout=output)) as run:
                result = vf.verify("servidor-teste", p)
                self.assertEqual(result["scripts_sha256"], hashes)
                self.assertEqual(result["stress_ng_version"], "stress-ng, version OFFLINE")
                self.assertIn("stress-ng --version", run.call_args.args[0][-1])
            with patch.object(vf.subprocess, "run", return_value=SimpleNamespace(
                    stdout=output.replace(hashes[vf.NAMES[0]], "0"*64))):
                with self.assertRaisesRegex(ValueError, "script instalado divergente"):
                    vf.verify("servidor-teste", p)
            with patch.object(vf.subprocess, "run", return_value=SimpleNamespace(stdout=output.split("\nstress-ng")[0])):
                with self.assertRaisesRegex(ValueError, "versao"):
                    vf.verify("servidor-teste", p)

    def test_cpu_eventos_e_codigo_de_retorno(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            # Apenas dois comandos falsos: nenhuma unidade systemd ou carga real.
            for name, code in (("systemctl", "#!/bin/sh\nexit 3\n"),
                               ("systemd-run", '#!/bin/sh\nprintf "%s\\n" "$@" >&2\nexit "$FAKE_RC"\n')):
                f = p / name
                f.write_text(code)
                f.chmod(0o755)
            for rc in (0, 4):
                with self.subTest(rc=rc):
                    env = dict(os.environ, PATH=f"{p}:{os.environ['PATH']}", FAKE_RC=str(rc))
                    r = subprocess.run(["bash", str(ROOT / "experiments/stress-ng/tcc2-cpu.sh"), "180", "90"],
                                       env=env, capture_output=True, text=True)
                    self.assertEqual(r.returncode, rc)
                    self.assertIn("stress_start,", r.stdout)
                    self.assertIn("cpu-load=90 timeout=180s", r.stdout)
                    self.assertIn("stress_end,", r.stdout)
                    self.assertIn(f"rc={rc}", r.stdout)
                    self.assertIn("stress-ng\n--cpu\n0\n--cpu-load\n90\n", r.stderr)


if __name__ == "__main__":
    unittest.main()
