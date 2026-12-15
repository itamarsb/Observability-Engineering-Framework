"""Regressao da calibracao C0, com fixtures artificiais e arquivos temporarios."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from derive_slo import derivar


class CalibracaoSLO(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.ids = [f"C0-r0{i}-20261120T12000{i}Z" for i in range(1, 4)]
        for i, rid in enumerate(self.ids):
            self.piloto(rid, p95=(12, 13, 14)[i], p99=(24, 25, 27)[i])

    def piloto(self, rid, p95=13, p99=25, *, classe="VALIDA", erro=0, disp=100, vazao=16, **alteracoes):
        p = self.base / rid
        (p / "analysis").mkdir(parents=True, exist_ok=True)
        m = dict(run_id=rid, scenario="C0", repetition=rid.split("-")[1],
                 kind="pilot", commit="a" * 40, protocol_version="v1-rascunho",
                 base_url="http://10.10.10.1:8080", n=20000,
                 expected_digest="b" * 64, rate_rps=16.0, warmup_s=60, phase_s=180,
                 total_s=240, http_timeout="2s", pre_vus=50, max_vus=100,
                 probe_interval_s=5.0, probe_timeout_s=2.0, intervention="none",
                 intervention_args="", intervention_duration_s=180,
                 compose_project="tcc2", k6_exit_code=0,
                 generator=dict(host="notebook", kernel="test", k6="test", python="test"))
        m.update(alteracoes)
        manifest = p / "manifest.json"
        manifest.write_text(json.dumps(m), encoding="utf-8")
        (p / "checksums.sha256").write_text(
            f"{hashlib.sha256(manifest.read_bytes()).hexdigest()}  ./manifest.json\n",
            encoding="utf-8")
        (p / "notes.md").write_text(f"- Classificacao final: {classe}\n", encoding="utf-8")
        row = dict(run_id=rid, cenario="C0", repeticao=rid.split("-")[1], fase="util",
                   respostas_corretas=2880, dropped_iterations=0, p95_ms=p95, p99_ms=p99,
                   sonda_metodo="agenda_v1", sondas_previstas=36, sondas_executadas=36,
                   sondas_corretas=36 if disp == 100 else 35, erro_composto_pct=erro,
                   disponibilidade_pct=disp, vazao_sucesso_rps=vazao)
        with (p / "analysis" / "phases.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(row))
            w.writeheader()
            w.writerow(row)

    def test_limites_empiricos_e_selecao_explicita(self):
        # Piloto adicional nao selecionado nao entra na mediana.
        self.piloto("C0-r01-20261121T120001Z", p95=500, p99=700)
        _, med95, med99, metas = derivar(self.base, self.ids)
        self.assertEqual((med95, med99), (13, 25))
        self.assertEqual(metas, dict(SLO_P95_MS=14, SLO_P99_MS=27,
                                    SLO_ERRO_MAX_PCT=0, SLO_SONDA_MIN_PCT=100,
                                    SLO_VAZAO_MIN_FRACAO=1))

    def test_limites_com_variacao_e_decimais(self):
        from decimal import Decimal
        self.piloto(self.ids[0], p95="14.125", p99="27.75",
                    erro="0.25", disp="97.222", vazao="15.5")
        _, _, _, metas = derivar(self.base, self.ids)
        self.assertEqual(metas, dict(SLO_P95_MS=Decimal("14.125"),
                                    SLO_P99_MS=Decimal("27.75"),
                                    SLO_ERRO_MAX_PCT=Decimal("0.25"),
                                    SLO_SONDA_MIN_PCT=Decimal("97.222"),
                                    SLO_VAZAO_MIN_FRACAO=Decimal("0.96875")))

    def test_quantidade_e_duplicatas(self):
        for ids in (self.ids[:2], self.ids + [self.ids[0]], [self.ids[0]] * 3):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                derivar(self.base, ids)

    def test_repeticoes_distintas(self):
        extra = "C0-r01-20261121T120001Z"
        self.piloto(extra)
        with self.assertRaisesRegex(ValueError, "repeticao"):
            derivar(self.base, [self.ids[0], extra, self.ids[2]])

    def test_pendente_invalida_e_classificacao_ambigua(self):
        for classe in ("PENDENTE", "INVALIDA", "VALIDA\n- Classificacao final: VALIDA"):
            self.piloto(self.ids[0], classe=classe)
            with self.subTest(classe=classe), self.assertRaisesRegex(ValueError, "classificacao"):
                derivar(self.base, self.ids)

    def test_parametros_divergentes(self):
        for alteracao in (dict(rate_rps=20), dict(commit="c" * 40),
                          dict(phase_s=200, total_s=260)):
            self.piloto(self.ids[0], **alteracao)
            with self.subTest(alteracao=alteracao), self.assertRaisesRegex(ValueError, "divergentes"):
                derivar(self.base, self.ids)

    def test_nao_aceita_sintetico_ou_campanha(self):
        for alteracao in (dict(synthetic=True), dict(kind="campaign"), dict(scenario="C2")):
            self.piloto(self.ids[0], **alteracao)
            with self.subTest(alteracao=alteracao), self.assertRaisesRegex(ValueError, "manifesto"):
                derivar(self.base, self.ids)

    def test_percentis_invalidos(self):
        for p95, p99 in (("NaN", 25), (10, ""), (30, 25), (-1, 25), (10, "Infinity")):
            self.piloto(self.ids[0], p95, p99)
            with self.subTest(p95=p95, p99=p99), self.assertRaises(ValueError):
                derivar(self.base, self.ids)

    def test_integridade(self):
        p = self.base / self.ids[0] / "manifest.json"
        p.write_text(p.read_text() + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "integridade"):
            derivar(self.base, self.ids)

    def test_cobertura_sonda_incompleta_ou_antiga(self):
        csv_path = self.base / self.ids[0] / "analysis" / "phases.csv"
        original = csv_path.read_text(encoding="utf-8")
        for antigo in (False, True):
            with csv_path.open(newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            rows[0]["sondas_executadas"] = "36" if antigo else "12"
            rows[0]["sonda_metodo"] = "antigo" if antigo else "agenda_v1"
            with csv_path.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
            with self.subTest(antigo=antigo), self.assertRaisesRegex(ValueError, "cobertura temporal"):
                derivar(self.base, self.ids)
            csv_path.write_text(original, encoding="utf-8")

    def test_falha_k6(self):
        self.piloto(self.ids[0], k6_exit_code=1)
        with self.assertRaisesRegex(ValueError, "k6"):
            derivar(self.base, self.ids)

    def test_gravacao_e_congelamento(self):
        slo = self.base / "slo.env"
        protocolo = self.base / "protocol-v1.md"
        common = self.base / "common.env"
        slo.write_text("SLO_P95_MS=\nSLO_P99_MS=\nSLO_ERRO_MAX_PCT=\nSLO_SONDA_MIN_PCT=\nSLO_VAZAO_MIN_FRACAO=\n")
        protocolo.write_text("| Metas (SLO) | P95 <= ____; P99 <= ____ (regra: limite menos favoravel dos pilotos C0); erro <= ____% |\n")
        common.write_text("PROTOCOL_VERSION=v1-rascunho\n")
        cmd = [sys.executable, str(ROOT / "scripts/derive_slo.py"), str(self.base),
               "--pilotos", *self.ids, "--slo", str(slo), "--protocolo", str(protocolo),
               "--common", str(common)]
        antes = (slo.read_bytes(), protocolo.read_bytes())
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((slo.read_bytes(), protocolo.read_bytes()), antes)
        r = subprocess.run(cmd + ["--gravar", "--sim"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SLO_P95_MS=14", slo.read_text())
        self.assertIn("SLO_P99_MS=27", slo.read_text())
        self.assertIn("SLO_ERRO_MAX_PCT=0", slo.read_text())
        self.assertIn("SLO_SONDA_MIN_PCT=100", slo.read_text())
        self.assertIn("SLO_VAZAO_MIN_FRACAO=1", slo.read_text())
        for rid in self.ids:
            self.assertIn(rid, protocolo.read_text())
        self.assertIn("erro <= 0%", protocolo.read_text())
        depois = (slo.read_bytes(), protocolo.read_bytes())
        common.write_text("PROTOCOL_VERSION=v1\n")
        r = subprocess.run(cmd + ["--gravar", "--sim"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual((slo.read_bytes(), protocolo.read_bytes()), depois)


if __name__ == "__main__":
    unittest.main()
