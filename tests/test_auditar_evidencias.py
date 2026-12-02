"""Testes offline da auditoria de evidencias, sem acesso a Grafana."""
import base64
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from auditar_evidencias import audit, correlate, log_candidates, metric_info, normalize_trace, METRICS
from analyze_run import iso
from run_context import _request_completed

RID = "SINT-C0-r01-20261120T120001Z"
TID = "1234567890abcdef1234567890abcdef"
T0 = 1800000000
OFFSET = .5


class AuditoriaEvidencias(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name) / RID
        self.server = self.run / "server"
        (self.server / "traces").mkdir(parents=True)
        (self.run / "analysis").mkdir()
        self.write(self.run / "manifest.json", {"run_id": RID, "kind": "synthetic", "clock_offset_s": OFFSET})
        with (self.run / "analysis/phases.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["fase", "inicio_utc", "fim_utc"])
            w.writerow(["aquecimento", iso(T0-5), iso(T0)])
            w.writerow(["util", iso(T0), iso(T0+15)])
        for name in METRICS:
            self.write(self.server / f"prom-{name}.json", {"status": "success", "data": {
                "resultType": "matrix", "result": [{"metric": {"job":"node"},
                "values": [[T0+OFFSET, "10"], [T0+OFFSET+5, "12"], [T0+OFFSET+10, "11"]]}]}})
        self.logs([self.event(RID, T0+OFFSET+1)])
        self.write(self.server / "traces" / (TID+".json"), self.trace(RID))

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    @staticmethod
    def event(rid, ts):
        return {"ts_ns": round(ts*1e9), "line": "request_completed",
                "fields": {}, "structured_metadata": {"run_id": rid, "route": "/work",
                "trace_id": TID, "duration_ms": "9", "status_code": "200"}}

    def logs(self, entries):
        (self.server / "loki-api.jsonl").write_text("\n".join(json.dumps(e) for e in entries)+"\n",
                                                   encoding="utf-8")

    @staticmethod
    def trace(rid, tid=TID):
        return {"trace": {"batches": [{"scopeSpans": [{"spans": [
            {"traceId": tid, "name": "GET /work", "attributes": [
                {"key": "tcc2.run_id", "value": {"stringValue": rid}}]},
            {"traceId": tid, "name": "calcular_hash"}]}]}]}}

    def test_correlacao_e_rastreabilidade(self):
        result = audit(self.run)
        self.assertEqual(result["status"], "CORRELACAO_CONFIRMADA")
        self.assertTrue(result["dados_sinteticos"])
        self.assertEqual(len(result["pairs"]), 1)
        self.assertEqual(result["pairs"][0]["trace_id"], TID)
        self.assertEqual(result["metrics"]["cpu_host_pct"]["util"][0]["samples"], 3)
        self.assertTrue(all(len(i["sha256"]) == 64 for i in result["inputs"]))

    def test_exclui_sonda_outra_execucao_e_fora_da_fase(self):
        self.logs([self.event(RID+"-probe", T0+OFFSET+1),
                   self.event(RID+"-outro", T0+OFFSET+1),
                   self.event(RID, T0+OFFSET-1),
                   self.event(RID, T0+OFFSET+15)])
        result = audit(self.run)
        self.assertEqual(result["loki_request_completed"], 0)
        self.assertEqual(result["pairs"], [])
        self.assertEqual(result["status"], "PENDENCIA")

    def test_trace_incompativel_nao_confirma(self):
        for trace in (self.trace("outro"), self.trace(RID, "f"*32), {"trace": {}}):
            self.write(self.server / "traces" / (TID+".json"), trace)
            self.assertEqual(audit(self.run)["pairs"], [])

    def test_normalizacao_hex_e_otlp_base64(self):
        self.assertEqual(normalize_trace(TID.upper()), TID)
        b64 = base64.b64encode(bytes.fromhex(TID)).decode()
        self.assertEqual(normalize_trace(b64), TID)
        self.assertIsNotNone(correlate(self.trace(RID, b64), TID, RID))
        self.assertIsNone(normalize_trace("0"*32))
        self.assertIsNone(normalize_trace("invalido!"))

    def test_metrica_ausente_nao_vira_zero(self):
        (self.server / "prom-p95_server_ms.json").unlink()
        result = audit(self.run)
        self.assertNotIn("p95_server_ms", result["metrics"])
        self.assertEqual(result["status"], "PENDENCIA")
        self.assertEqual(len(result["pairs"]), 1)

    def test_lacunas_e_nan(self):
        p = self.server / "prom-cpu_host_pct.json"
        self.write(p, {"status":"success","data":{"resultType":"matrix","result":[
            {"metric":{}, "values":[[T0+OFFSET, "10"], [T0+OFFSET+5,"NaN"]]}]}})
        s = metric_info(p, T0+OFFSET, T0+OFFSET+15)[0]
        self.assertEqual(s["samples"], 1)
        self.assertEqual(s["max_gap_s"], 15)

    def test_log_interno_nao_inclui_sonda(self):
        attrs = {"event":"request_completed", "route":"/work", "run_id":RID, "duration_ms":9}
        self.assertEqual(_request_completed(attrs, "", RID), 9)
        attrs["run_id"] += "-probe"
        self.assertIsNone(_request_completed(attrs, "", RID))


if __name__ == "__main__":
    unittest.main()
