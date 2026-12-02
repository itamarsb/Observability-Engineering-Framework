"""Regressao da cobertura da sonda pela agenda independente do CSV."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_run import load_probe, phase_stats, probe_counts, iso, SONDA_METODO

ANCHOR = 1_800_000_000.0
INTERVAL = 5.0
RID = "C0-r01-20261120T120001Z"


class CoberturaSonda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "probe.csv"

    def gravar(self, seqs, *, missed=(), failed=(), errado=None, timestamp_errado=None):
        with self.path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["run_id", "seq", "scheduled_utc", "started_utc", "finished_utc",
                        "missed", "success"])
            for i in seqs:
                t = ANCHOR + i * INTERVAL
                w.writerow(["outro" if i == errado else RID, i,
                            iso(t + (1 if i == timestamp_errado else 0)),
                            "" if i in missed else iso(t),
                            "" if i in missed else iso(t + 0.01),
                            str(i in missed).lower(), str(i not in missed and i not in failed).lower()])

    def carregar(self):
        return load_probe(self.path, ANCHOR, INTERVAL, RID)

    def stats(self, a=0, b=180):
        return phase_stats("util", ANCHOR + a, ANCHOR + b, [], [], [],
                           self.carregar(), ANCHOR, INTERVAL)

    def test_completa_36_oportunidades_em_180_segundos(self):
        self.gravar(range(36))
        s = self.stats()
        self.assertEqual(s["sonda_metodo"], SONDA_METODO)
        self.assertEqual((s["sondas_previstas"], s["sondas_executadas"], s["sondas_corretas"]),
                         (36, 36, 36))
        self.assertEqual(s["cobertura_pct"], 100)
        self.assertTrue(s["disponibilidade_comparavel"])

    def test_interrupcao_no_final(self):
        self.gravar(range(12))
        s = self.stats()
        self.assertEqual((s["sondas_previstas"], s["sondas_executadas"]), (36, 12))
        self.assertAlmostEqual(s["cobertura_pct"], 33.333, places=3)
        self.assertFalse(s["disponibilidade_comparavel"])

    def test_lacuna_no_inicio_e_meio(self):
        self.gravar(i for i in range(36) if i not in (0, 11, 12))
        s = self.stats()
        self.assertEqual((s["sondas_previstas"], s["sondas_executadas"]), (36, 33))
        self.assertFalse(s["disponibilidade_comparavel"])

    def test_missed_nao_conta_como_falha_http(self):
        self.gravar(range(36), missed=(3,), failed=(4,))
        s = self.stats()
        self.assertEqual((s["sondas_executadas"], s["sondas_corretas"]), (35, 34))
        self.assertFalse(s["disponibilidade_comparavel"])

    def test_falha_http_e_tentativa_executada(self):
        self.gravar(range(36), failed=(3, 4))
        s = self.stats()
        self.assertEqual(s["cobertura_pct"], 100)
        self.assertEqual(s["sondas_corretas"], 34)
        self.assertLess(s["disponibilidade_pct"], 100)
        self.assertTrue(s["disponibilidade_comparavel"])

    def test_arquivo_ausente_ou_so_cabecalho(self):
        for criar in (False, True):
            if criar:
                self.gravar([])
            s = self.stats()
            self.assertEqual((s["sondas_previstas"], s["sondas_executadas"]), (36, 0))
            self.assertEqual(s["cobertura_pct"], 0)
            self.assertIsNone(s["disponibilidade_pct"])
            self.assertFalse(s["disponibilidade_comparavel"])

    def test_fases_semiabertas_sem_dupla_contagem(self):
        self.gravar(range(8))
        rows = self.carregar()
        self.assertEqual(probe_counts(ANCHOR + 2, ANCHOR + 15, rows, ANCHOR, INTERVAL), (2, 2, 2))
        self.assertEqual(probe_counts(ANCHOR + 15, ANCHOR + 22, rows, ANCHOR, INTERVAL), (2, 2, 2))

    def test_duplicata_run_id_e_horario_divergente(self):
        for seqs, args in (([0, 0], {}), ([0, 1], {"errado": 1}),
                           ([0, 1], {"timestamp_errado": 1})):
            with self.subTest(args=args, seqs=seqs):
                self.gravar(seqs, **args)
                with self.assertRaises(ValueError):
                    self.carregar()


if __name__ == "__main__":
    unittest.main()
