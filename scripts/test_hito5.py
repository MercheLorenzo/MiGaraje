"""Contratos sin cuenta de AWS, certificados públicos ni credenciales reales."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock, patch

import h5_report as report
import hito5 as cli

sys.path.insert(0, str(cli.ROOT / "deploy"))
import hito5_host as host
import pipeline

SHA = "a" * 40
MARKER = "blue-" + SHA
TRIAL = "1abcdeff"


def ingress(port):
    return {
        "FromPort": port,
        "ToPort": port,
        "IpProtocol": "tcp",
        "IpRanges": [{"CidrIp": "0.0.0.0/0"}],
    }


def fake_sample():
    return {
        "cpu_pct": 15,
        "ram_pct": 48,
        "containers": {
            k: {"health": "healthy", "mem_mib": 17.4, "cpu_pct": 1}
            for k in (*host.SERVICES, "db")
        },
    }


class Contracts(unittest.TestCase):
    def test_only_acme_and_tls(self):
        pipeline.check_ingress([], False)
        pipeline.check_ingress([ingress(443), ingress(80)], True)
        for port in (22, 5432, 8081, 8090, 18081, 28081):
            with self.assertRaises(ValueError):
                pipeline.check_ingress([ingress(80), ingress(443), ingress(port)], True)
        with self.assertRaises(ValueError):
            pipeline.check_ingress([ingress(443)], False)
        for change in (
            {"ToPort": 444},
            {"Ipv6Ranges": [{}]},
            {"UserIdGroupPairs": [{}]},
            {"IpProtocol": "udp"},
            {"IpRanges": [{"CidrIp": "127.0.0.1/32"}]},
        ):
            with self.assertRaises(ValueError):
                pipeline.check_ingress([ingress(80), ingress(443) | change], True)

    def test_nginx_routes(self):
        ip = "192.0.2.1"
        acme = host.nginx(ip, False)
        self.assertIn("return 404", acme)
        self.assertNotIn("proxy_pass", acme)
        https = host.nginx(ip, True)
        self.assertIn("listen 443 ssl", https)
        self.assertIn("127.0.0.1:8081", https)
        self.assertNotIn("18081", https)
        self.assertIn("TLSv1.2 TLSv1.3", https)

    def test_marker_and_auth(self):
        def request(url, path):
            return (
                401 if path.startswith("/api") else 200,
                True if path == "/" else {"status": "ok"},
                MARKER,
            )

        with (
            patch.object(cli, "request", side_effect=request),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            meta = {"url": "https://192.0.2.1"}
            cli.smoke(meta, SHA)
            self.assertEqual(meta["http"]["/api/vehicles"], 401)
            with self.assertRaises(SystemExit):
                cli.smoke(meta, "b" * 40)
        with (
            patch.object(cli, "request", return_value=(200, {"status": "ok"}, MARKER)),
            self.assertRaises(SystemExit),
        ):
            cli.smoke(meta, SHA)

    def test_protect_existing_vehicle(self):
        with patch.object(
            cli,
            "request",
            side_effect=[
                (200, {"user": {"role": "user"}, "token": "fake"}, None),
                (200, [{"brand": "Other"}], None),
            ],
        ) as api:
            with self.assertRaises(SystemExit):
                cli.dataset("https://192.0.2.1", ("demo", "dummy"), True)
            self.assertEqual(api.call_count, 2)

    def test_ssm_scope(self):
        with patch.object(cli, "aws") as aws:
            with self.assertRaises(SystemExit):
                cli.ssm("i-1", "AWS-RunShellScript", "Start")
            aws.assert_not_called()
        resp = Mock(
            returncode=0,
            stdout=json.dumps(
                {
                    "Status": "Success",
                    "ResponseCode": 0,
                    "StandardOutputContent": '{"ready":true}',
                }
            ),
        )
        with (
            patch.object(cli, "runcmd", return_value=resp),
            patch.object(cli.time, "sleep"),
            patch.object(cli, "aws", return_value={"Command": {"CommandId": "x"}}),
        ):
            self.assertTrue(
                cli.ssm("i-1", "migaraje-h4-release-h5-aaaaaaaaaaaa", "Ready")["ready"]
            )

    def test_redact_and_scope(self):
        e = {
            "timestamp": "2026-12-26T01:02:03+00:00",
            "level": "INFO",
            "event": "http.request",
            "service": "gateway-service",
            "method": "GET",
            "route": "/api/vehicles",
            "status": 200,
            "duration_ms": 4.2,
            "request_id": TRIAL + "-0002-4123-8abc-abcdefabcdef",
            "token": "PRIVATE",
            "body": "PRIVATE",
        }
        raw = "PRIVATE\n" + json.dumps(e) + "\n" + json.dumps(e | {"route": "/PRIVATE"})
        clean = list(host.filtered_logs(raw, TRIAL, "gateway-service"))
        self.assertEqual(len(clean), 1)
        self.assertEqual(clean[0]["phase"], "load")
        self.assertNotIn("PRIVATE", json.dumps(clean))
        self.assertFalse(list(host.filtered_logs(raw, "00000000", "gateway-service")))

    def test_samples(self):
        self.assertEqual(host.mib("1.5GiB"), 1536)
        self.assertEqual(host.mib("512KiB"), 0.5)
        names = host.active("blue")
        self.assertEqual(len(names), 8)
        stats = "\n".join(
            json.dumps({"Name": name, "CPUPerc": "1.50%", "MemUsage": "9MiB / 7GiB"})
            for name in names
        )
        health = "\n".join("/" + n + " healthy" for n in names)
        with (
            patch.object(host, "ticks", side_effect=[(1, 1), (101, 31)]),
            patch.object(host, "run", side_effect=[stats, health]),
            patch.object(
                Path,
                "read_text",
                return_value="MemTotal: 100 kB\nMemAvailable: 45 kB\n",
            ),
        ):
            data = host.observe(MARKER)
        self.assertEqual((data["cpu_pct"], data["ram_pct"]), (70, 55))
        self.assertEqual(report.summarize([data])[4], 72)

    def test_report_and_incomplete(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            folder = Path(tmp)
            cli.save(
                folder / "contexto.json",
                {
                    "trial": TRIAL,
                    "release": MARKER,
                    "url": "https://192.0.2.1",
                    "az": "eu-north-1a",
                    "instance_type": "m7i-flex.large",
                    "client": "prueba",
                    "k6": cli.K6,
                    "started": "inicio",
                    "ended": "fin",
                    "margin_min": 10,
                    "state": "completa",
                    "post_check": True,
                },
            )
            data = {
                "trial": TRIAL,
                "release": MARKER,
                "windows": {},
                "events": [],
                "samples": [],
            }
            rows = []
            for n, p in enumerate(report.NAMES):
                t = 1000 + 100 * n
                data["windows"][p] = {"first": t, "last": t + 9, "hits": 10}
                data["events"].append({"phase": p})
                for k in (3, 6):
                    data["samples"].append(
                        dict(
                            fake_sample(),
                            utc=datetime.fromtimestamp(t + k, UTC).isoformat(),
                        )
                    )
                rows.append(
                    {
                        "phase": p,
                        "requests": 10,
                        "vus": [1, 1, 3, 6, 1][n],
                        "seconds": 10,
                        "rps": 1,
                        "window_complete": True,
                        "p95_ms": 22,
                        "p99_ms": 40,
                        "failures": 0,
                        "failure_pct": 0,
                        "http_5xx": 0,
                        "http_5xx_pct": 0,
                        "http_4xx": 0,
                        "timeouts": 0,
                        "invalid_body": 0,
                    }
                )
            cli.save(folder / "ec2.json", data)
            for name, part in (("smoke", rows[:1]), ("suite", rows[1:])):
                cli.save(
                    folder / (name + ".json"),
                    {"phases": part, "aborted": False, "thresholds_ok": True},
                )
            self.assertTrue(report.write_report(folder))
            readme = folder / "publicar/README.md"
            self.assertIn("Se observó recuperación", readme.read_text(encoding="utf-8"))
            data["windows"].pop("load")
            cli.save(folder / "ec2.json", data)
            self.assertFalse(report.write_report(folder))
            self.assertIn("Evidencia parcial", readme.read_text(encoding="utf-8"))

    def test_deployment_evidence(self):
        ci = {
            "path": ".github/workflows/ci.yml",
            "head_sha": SHA,
            "head_branch": "main",
            "event": "push",
            "conclusion": "success",
        }
        cd = {
            "path": ".github/workflows/cd.yml",
            "event": "workflow_run",
            "conclusion": "success",
        }
        logs = f"PRIVATE /actions/runs/123) terraform plan -detailed-exitcode = 0 solo TCP 80/443 IPv4 HEALTH_OK frontend gateway live ready auth401 services=7 DEPLOYED blue {SHA} 45"
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cli.h4, "api", side_effect=[ci, cd, ci, cd]),
            patch.object(cli.h4, "run", side_effect=[logs, logs.replace("= 0", "= 2")]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            folder = Path(tmp)
            cli.save(
                folder / "contexto.json",
                {
                    "cd": "456-1",
                    "release": MARKER,
                    "checked_utc": "prueba",
                    "url": "https://192.0.2.1",
                    "az": "eu-north-1a",
                    "instance_type": "prueba",
                },
            )
            (folder / "publicar").mkdir()
            (folder / "publicar/README.md").touch()
            args = (folder, "123", "2027-01-02T09:05Z", "2027-01-02T11:05Z")
            cli.evidence(*args)
            text = (folder / "publicar/DESPLIEGUE.md").read_text(encoding="utf-8")
            self.assertIn("456/attempts/1", text)
            self.assertNotIn("PRIVATE", text)
            with self.assertRaises(SystemExit):
                cli.evidence(*args)

    def test_overload(self):
        rows = {
            k: {
                "rps": 3,
                "p95_ms": 10,
                "vus": 1,
                "failure_pct": 0,
                "http_4xx": 0,
                "timeouts": 0,
                "failures": 0,
            }
            for k in report.NAMES
        }
        rows["stress"].update(vus=6, p95_ms=30)
        rows["recovery"].update(p95_ms=50)
        findings = " ".join(
            report.analysis(rows, {n: report.summarize([fake_sample()]) for n in rows})
        )
        self.assertIn("Hay indicios de saturación", findings)
        self.assertIn("No se ha demostrado", findings)


if __name__ == "__main__":
    unittest.main(verbosity=2)
