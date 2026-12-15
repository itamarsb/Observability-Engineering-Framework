"""Testes offline do selo do protocolo; fixtures nao sao resultados."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import protocolo as pr
import validar_protocolo as vp


class ValidacaoProtocolo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name) / "scenarios"
        shutil.copytree(ROOT / "experiments/scenarios", self.d)
        self.p = self.d / "protocol-v1.md"

    def env(self, file, key, value):
        pr.gravar_env(self.d / file, key, str(value))

    def ready(self):
        self.env("common.env", "PROTOCOL_VERSION", "v1")
        self.env("campaign.env", "TEMP_MAX_C", 75)
        self.env("slo.env", "SLO_P95_MS", 14.125)
        self.env("slo.env", "SLO_P99_MS", 27.75)
        self.env("slo.env", "SLO_ERRO_MAX_PCT", 0)
        self.env("slo.env", "SLO_SONDA_MIN_PCT", 100)
        self.env("slo.env", "SLO_VAZAO_MIN_FRACAO", 0.96875)
        self.p.write_text(self.p.read_text().replace("____", "TESTE"), encoding="utf-8")
        for field, value in {
            "Demandas": "C0 = R0 = 16 RPS; C2 = 35 RPS; C3 = 60 RPS; C4-C7 = R0",
            "Perturbacoes": "C4: --cpu-load 90; C5: --vm-bytes 4G MemoryMax 5G; C6: netem delay 100 ms",
            "Metas (SLO)": "P95 <= 14.125 ms; P99 <= 27.75 ms; erro <= 0%; disponibilidade >= 100%; vazao/oferta >= 0.96875 (fracao); run_id: C0-r01-20261120T120001Z, C0-r02-20261120T120002Z, C0-r03-20261120T120003Z",
            "Seguranca": "MemAvailable >= 2 GiB; disco livre >= 20 GiB; temperatura < 75 C; abortar e registrar",
        }.items():
            pr.definir_linha_protocolo(self.p, field, value)

    def cli(self, *extra):
        return vp.main(["--diretorio", str(self.d), *extra])

    def test_rascunho_recusado(self):
        with self.assertRaisesRegex(ValueError, "rascunho"):
            vp.validate(self.d)
        self.assertEqual(self.cli("--selar"), 1)
        self.assertFalse((self.d / vp.LOCK).exists())

    def test_sem_selo_recusado_e_selo_valido(self):
        self.ready()
        self.assertEqual(self.cli(), 1)
        self.assertEqual(self.cli("--selar"), 0)
        self.assertEqual(self.cli(), 0)
        self.assertEqual(self.cli("--selar"), 1)

    def test_alteracao_apos_selo(self):
        self.ready()
        self.assertEqual(self.cli("--selar"), 0)
        self.env("campaign.env", "CPU_REPOUSO_MAX_PCT", 24)
        self.assertEqual(self.cli(), 1)

    def test_campos_pendentes(self):
        self.ready()
        pr.definir_linha_protocolo(self.p, "Gerador", "notebook ____")
        self.assertEqual(self.cli("--selar"), 1)

    def test_taxas_metas_temperatura_e_perturbacoes(self):
        for file, key, value in (
            ("C2.env", "RATE", 36),
            ("C4.env", "RATE", 20),
            ("C5.env", "INTERVENTION_ARGS", '"6G 7G"'),
            ("C6.env", "INTERVENTION_ARGS", '"200"'),
            ("campaign.env", "TEMP_MAX_C", 80),
            ("slo.env", "SLO_P99_MS", 125),
            ("slo.env", "SLO_ERRO_MAX_PCT", 1),
            ("slo.env", "SLO_SONDA_MIN_PCT", 99),
            ("slo.env", "SLO_VAZAO_MIN_FRACAO", 0.95),
            ("slo.env", "SLO_COBERTURA_PCT", 99),
        ):
            with self.subTest(file=file, key=key):
                self.ready()
                before = (self.d / file).read_bytes()
                self.env(file, key, value)
                self.assertEqual(self.cli("--selar"), 1)
                (self.d / file).write_bytes(before)

    def test_campanha_real_rascunho_bloqueada_sem_ssh(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/run_campaign.py"), "--dry-run"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("PROTOCOLO RECUSADO", r.stderr)

    def test_sem_servidor_nao_usa_executor_real(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/run_campaign.py"), "--sem-servidor", "--dry-run"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
